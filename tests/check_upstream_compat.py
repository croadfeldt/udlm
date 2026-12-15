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

# Breaks waiting for Chris (row 205). (class, the reason) -> the change. Empty: every break the fork made is a
# deprecated field or edge form, and each removal waits for the major bundle (croadfeldt/udlm#72).
AWAITING = {}

# Breaks Chris accepted for the next push upstream. (class, the reason) -> why it may ship as it is.
ACCEPTED = {
    ("Machine.VM", "outputs.ip_addresses gained 'items', which upstream's did not have"):
        "requested by the upstream reviewer in dcm-project/udlm#767; rejects only non-address values (Chris, 2026-12-15)",
    ("Machine.VM", "outputs.mac_addresses gained 'items', which upstream's did not have"):
        "requested by the upstream reviewer in dcm-project/udlm#767; rejects only non-address values (Chris, 2026-12-15)",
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


def _bounds(card):
    lo, _, hi = (card or "0..n").partition("..")
    return int(lo), (float("inf") if hi in ("n", "*", "") else int(hi))


# Keywords that narrow what a schema node accepts. One added to a field or output upstream already had (with no
# such keyword there) refuses some value upstream accepted.
NARROWING = ("pattern", "items", "$ref", "format", "const", "enum", "maxLength", "minLength", "maxItems", "minItems",
             "minimum", "maximum", "propertyNames", "not")


def _added_constraints(old, new, where, out):
    if not (isinstance(old, dict) and isinstance(new, dict)):
        return
    for key in NARROWING:
        if key in new and key not in old:
            out.append(f"{where} gained {key!r}, which upstream's did not have")
    if new.get("additionalProperties") is False and old.get("additionalProperties") is not False:
        out.append(f"{where} closed to unknown keys")
    for name in set(new.get("required") or []) - set(old.get("required") or []):
        out.append(f"{where} now requires {name!r}")
    for name, node in (new.get("properties") or {}).items():
        if name in (old.get("properties") or {}):
            _added_constraints(old["properties"][name], node, f"{where}.{name}", out)
    if isinstance(new.get("items"), dict) and isinstance(old.get("items"), dict):
        _added_constraints(old["items"], new["items"], f"{where}[]", out)


def tightened(old, new):
    """Major reasons compat-check does not give. compat-check flags a field that became required only when the field
    existed before, and it does not read cardinality or constraints. So: a new field the fork requires; a constraint
    added to a field or output upstream already had; a kept relationship whose cardinality narrowed (an edge
    upstream let a record leave out, min 0, that the fork now requires)."""
    out = []
    o_fields, _ = compat.field_index(old.get("spec") or {})
    n_fields, n_req = compat.field_index(new.get("spec") or {})
    out += [f"new spec field {f!r} is required" for f in sorted(n_req) if f not in o_fields and f in n_fields]
    for part in ("spec", "outputs"):
        o, n = old.get(part) or {}, new.get(part) or {}
        if part == "outputs" and "properties" not in n:              # outputs are served as a bare field map
            o, n = {"properties": o}, {"properties": n}
        found = []
        _added_constraints(o, n, part, found)
        out += [f for f in found if not f.startswith(f"{part} now requires")]   # new fields: counted above
    key = lambda r: (r.get("name"), r.get("edge_type"), r.get("target"))   # one class may hold one edge type
    kept = {key(r): r for r in new.get("relationships") or []}             # to one target under several names
    for r in old.get("relationships") or []:
        n = kept.get(key(r))
        if n is None:
            continue
        (olo, ohi), (nlo, nhi) = _bounds(r.get("cardinality")), _bounds(n.get("cardinality"))
        if nlo > olo or nhi < ohi:
            out.append(f"relationship {(r.get('edge_type'), r.get('target'))!r} narrowed from "
                       f"{r.get('cardinality') or '0..n'} to {n.get('cardinality') or '0..n'}")
    return out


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
        for reason in dict.fromkeys((reasons["major"] if level == "major" else []) + tightened(old, new)):
            if aliased(rt, reason, forms):
                continue
            if (rt, reason) in ACCEPTED:
                found.add((rt, reason))
                continue
            if (rt, reason) in AWAITING:
                found.add((rt, reason))
                continue
            fails.append(f"{rt}: {reason} breaks upstream {old.get('version')}; keep what upstream accepted legal "
                         f"(an optional field, or a deprecated edge form in registry/edge-types.yaml) or wait for the major")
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
        ("an optional edge made required fails",
         ("Machine.VM", dict(old, relationships=[{"edge_type": "contained_by", "target": "Subnet", "cardinality": "0..1"}]),
          dict(old, relationships=[{"edge_type": "contained_by", "target": "Subnet", "cardinality": "1..1"}])), 1),
        ("a new required field fails",
         ("Machine.VM", old, dict(old, spec={"properties": {"a": {}, "b": {}}, "required": ["b"]})), 1),
        ("a pattern added to an existing output fails",
         ("Machine.VM", dict(old, outputs={"ip": {"type": "array"}}),
          dict(old, outputs={"ip": {"type": "array", "items": {"pattern": "^x$"}}})), 1),
        ("an edge loosened passes",
         ("Machine.VM", dict(old, relationships=[{"edge_type": "contained_by", "target": "Subnet", "cardinality": "1..1"}]),
          dict(old, relationships=[{"edge_type": "contained_by", "target": "Subnet", "cardinality": "0..n"}])), 0),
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
    fails += [f"stale entry {rt}: {reason} — the break is gone; remove the entry"
              for rt, reason in sorted((set(AWAITING) | set(ACCEPTED)) - found)]
    accepted = len(found & set(ACCEPTED))
    for f in fails:
        print("FAIL", f)
    for rt, reason in sorted(found & set(ACCEPTED)):
        print(f"  accepted  {rt}: {reason} — {ACCEPTED[(rt, reason)]}")
    print(f"upstream-compat: {len(fork)} served spec(s) compared with {ref}; {len(found) - accepted} break(s) awaiting "
          f"a ruling; {accepted} accepted; {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
