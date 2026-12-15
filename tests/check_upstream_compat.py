#!/usr/bin/env python3
"""The minor lane: nothing here breaks a class upstream has released, unless the old form stays accepted (row 205).

A branch holds additive and new work, and a breaking change only as its non-breaking half: the new form
lands and the old form stays accepted as a deprecated alias. The removals wait for one major later.

This compares every served spec under registry/generated/ with upstream's served spec of the same class,
using the REG-011 classification (registry/tools/compat-check.py). Each change that classifies as a major
must be one of:

  - a removed relationship whose old edge is listed in registry/edge-types.yaml `deprecated_forms`, so a
    record that still carries it is accepted and read as its new form; or
  - a break listed in AWAITING below, which Chris has yet to rule on. The list only shrinks: an entry the
    comparison no longer finds fails as stale.

Anything else fails. Upstream is `refs/remotes/up/main`, fetched from dcm-project/udlm when it is missing;
the check fails closed if it cannot be read.

Usage: check_upstream_compat.py [upstream-ref]   |   check_upstream_compat.py --self-test
"""
import ast
import glob
import importlib.util
import json
import os
import subprocess
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPSTREAM_URL = "https://github.com/dcm-project/udlm.git"
_spec = importlib.util.spec_from_file_location("compat", os.path.join(ROOT, "registry", "tools", "compat-check.py"))
compat = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compat)

# Breaks with no cheap alias, waiting for Chris (row 205). (class, the compat-check reason) -> the change.
AWAITING = {
    ("Identity.Person", "removed relationship ('contained_by', 'IdentityGroup')"): "#58, row 193",
    ("Identity.ServiceAccount", "removed relationship ('contained_by', 'IdentityGroup')"): "#58, row 193",
    ("IPAddressPool", "removed relationship ('contained_by', 'VirtualNetwork')"): "#58, row 193",
    ("Volume.ZFS", "removed relationship ('contained_by', 'Machine.BareMetalHost')"): "#58, row 193",
    ("TestEvidence.VulnerabilityCheck", "removed spec field 'vex_statement_ref'"): "#58, row 193",
    ("VexStatement", "removed spec field 'document_url'"): "#18, row 179",
    ("Vulnerability", "removed spec field 'affected_ranges'"): "#18, row 179",
}


def _git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True)


def upstream_specs(ref):
    if _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0 and ref == "up/main":
        _git("fetch", "--quiet", UPSTREAM_URL, "main:refs/remotes/up/main")
    out = {}
    names = _git("ls-tree", "--name-only", ref, "registry/generated/")
    if names.returncode != 0:
        return None
    for p in names.stdout.split():
        if p.endswith(".json"):
            d = json.loads(_git("show", f"{ref}:{p}").stdout)
            if d.get("resource_type"):
                out[d["resource_type"]] = d
    return out


def _below(name, cls):
    return name == cls or name.startswith(cls + ".")


def aliased(holder, reason, forms):
    """Whether a major reason is a removed relationship whose old edge a deprecated form still accepts."""
    prefix = "removed relationship "
    if not reason.startswith(prefix):
        return False
    edge_type, target = ast.literal_eval(reason[len(prefix):])   # the tuple compat-check printed
    return any(_below(holder, f["declared_on"]) and f["written"] == edge_type and _below(target, f["target"])
               for f in forms)


def judge(fork, upstream, forms):
    """(failures, awaiting found) for every served spec compared with upstream's."""
    fails, found = [], set()
    for rt, new in sorted(fork.items()):
        old = upstream.get(rt)
        if old is None:
            continue                                          # new on the branch: additive
        level, reasons = compat.classify(old, new)
        for reason in reasons["major"] if level == "major" else []:
            if aliased(rt, reason, forms):
                continue
            if (rt, reason) in AWAITING:
                found.add((rt, reason))
                continue
            fails.append(f"{rt}: {reason} breaks upstream {old.get('version')}; keep the old form accepted as a "
                         f"deprecated alias (registry/edge-types.yaml `deprecated_forms`) or wait for the major")
    return fails, found


def self_test():
    forms = [{"declared_on": "Machine.VM", "target": "IPAddress", "written": "depends_on"}]
    old = {"version": "1.0.0", "spec": {"properties": {"a": {}}},
           "relationships": [{"edge_type": "depends_on", "target": "IPAddress"}]}
    cases = [
        ("an aliased edge change passes", ("Machine.VM", old, dict(old, relationships=[])), 0),
        ("the same change on a class the alias doesn't name fails", ("Workload", old, dict(old, relationships=[])), 1),
        ("a removed field fails", ("Machine.VM", old, dict(old, spec={"properties": {}})), 1),
        ("an added field passes", ("Machine.VM", old, dict(old, spec={"properties": {"a": {}, "b": {}}})), 0),
    ]
    bad = 0
    for name, (rt, o, n), want in cases:
        got = len(judge({rt: n}, {rt: o}, forms)[0])
        bad += got != want
        print(("  ok   " if got == want else "  FAIL ") + name)
    print(f"upstream-compat self-test: {len(cases)} case(s), {bad} failure(s)")
    return 1 if bad else 0


def main():
    if "--self-test" in sys.argv:
        return self_test()
    ref = next((a for a in sys.argv[1:] if not a.startswith("-")), "up/main")
    upstream = upstream_specs(ref)
    if not upstream:
        print(f"ERROR: cannot read upstream's served specs at {ref!r}; refusing to pass with nothing compared")
        return 2
    fork = {}
    for p in glob.glob(os.path.join(ROOT, "registry", "generated", "*.json")):
        d = json.load(open(p, encoding="utf-8"))
        if d.get("resource_type"):
            fork[d["resource_type"]] = d
    forms = (yaml.safe_load(open(os.path.join(ROOT, "registry", "edge-types.yaml"), encoding="utf-8"))
             .get("deprecated_forms") or {}).get("edges") or []
    fails, found = judge(fork, upstream, forms)
    fails += [f"stale AWAITING entry {rt}: {reason} — the break is gone; remove the entry"
              for rt, reason in sorted(set(AWAITING) - found)]
    for f in fails:
        print("FAIL", f)
    print(f"upstream-compat: {len(fork)} served spec(s) compared with {ref}; {len(found)} break(s) awaiting a "
          f"ruling; {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
