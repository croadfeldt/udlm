#!/usr/bin/env python3
"""Every document that validates upstream still validates on the fork, or its break is listed (row 205).

tests/check_upstream_compat.py compares served specs. This gate takes the documents themselves:
upstream's worked examples (records, policies, profiles, layers), taxonomies, class files, served
specs and walks.yaml, read from dcm-project/udlm main. It validates each with this branch's schemas
and validators (registry/tools/validate.py, the walk registry schema), checks each edge type upstream
names is still an edge type, and runs this branch's conformance suite over upstream's examples.

Upstream has no must-accept cases; its examples are what it promises to accept.

A failure is OK only when it belongs to a break listed in KNOWN: a ruling merged on the fork before
row 205 that changed a schema. Each waits for Chris. Any other failure fails the gate, and so does a
KNOWN entry that no longer matches anything.

A schema stops at the first errors, and validate.py runs its semantic checks only on a document the
schema passed. So a known break could hide a new one behind it. Where a known break is mechanical, the
gate first rewrites upstream's class files and served specs to the fork's form (the `.json` suffix,
`requirement: needs`, which is what a reader assumes) and counts what it rewrote. Then every other
check runs at full depth. Records are not rewritten: that would break their integrity seals.

Exit 0 = nothing new breaks.   check_upstream_documents.py [upstream-ref]
"""
import contextlib
import io
import os
import pathlib
import re
import subprocess
import sys
import tarfile
import tempfile
import warnings

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "registry" / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
UPSTREAM_URL = "https://github.com/dcm-project/udlm.git"

# (name, the ruling, does this failure line belong to it). Each matches one failure line: "<kind> <file>: <message>".
KNOWN = [
    ("served URL without .json", "row 190: every served URL ends in .json; an upstream `$id` or `type_ref` has none",
     lambda line: re.search(r"(\$id|type_ref): 'https://udlm\.dev/[^']*[0-9]' does not match", line)),
    ("depends_on relationship without requirement", "row 199: a class's depends_on states needs, wants or uses",
     lambda line: re.search(r"relationships/\d+: 'requirement' is a required property", line)),
    ("policy holding its own values", "row 184 (#19): a policy holds logic; its values moved to a policy configuration",
     lambda line: line.startswith("examples example-policy") and "Additional properties are not allowed" in line),
]


def _git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True)


def export(ref, into):
    if _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0 and ref == "up/main":
        _git("fetch", "--quiet", UPSTREAM_URL, "main:refs/remotes/up/main")
    out = _git("archive", "--format=tar", ref, "registry")
    if out.returncode != 0:
        return False
    with tarfile.open(fileobj=io.BytesIO(out.stdout)) as t:
        t.extractall(into, filter="data")
    return True


SERVED = re.compile(r"(https://udlm\.dev/registry/udlm/[0-9]+\.[0-9]+/[A-Za-z./]+/[0-9]+\.[0-9]+\.[0-9]+)(?![0-9.]*\.json)")


def rewrite(reg):
    """Rewrite upstream's class files and served specs to the fork's form for the two mechanical breaks.
    Returns {known name: documents rewritten}."""
    import json
    n = {"served URL without .json": 0, "depends_on relationship without requirement": 0}
    for path in list((reg / "classes").rglob("*.yaml")) + list((reg / "generated").glob("*.json")):
        text = path.read_text(encoding="utf-8")
        new = SERVED.sub(r"\1.json", text)
        n["served URL without .json"] += new != text
        doc = json.loads(new) if path.suffix == ".json" else yaml.safe_load(new)
        missing = [r for r in doc.get("relationships") or [] if r.get("edge_type") == "depends_on" and "requirement" not in r]
        for r in missing:
            r["requirement"] = "needs"
        n["depends_on relationship without requirement"] += bool(missing)
        if missing:
            new = json.dumps(doc, indent=2) if path.suffix == ".json" else yaml.safe_dump(doc, sort_keys=False)
        if new != text:
            path.write_text(new, encoding="utf-8")
    return n


def validated(kind, base, pick):
    """Failure lines from validate.py's dispatch over one upstream directory, and how many documents it read."""
    import validate as V
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        V.validate_path(base, pick, kind)
    lines, current, read = [], None, 0
    for line in buf.getvalue().splitlines():
        if line.startswith(("ok", "FAIL")):
            read += 1
            current = line.split()[1] if line.startswith("FAIL") else None
        elif current and line.strip().startswith("- "):
            lines.append(f"{kind} {current}: {line.strip()[2:]}")
    return lines, read


def failures(up):
    import validate as V
    import conformance
    warnings.filterwarnings("ignore")
    reg = up / "registry"
    out, counts = [], {}
    rewritten = rewrite(reg)
    for kind, pick in [
        ("examples", V.pick_instance),
        ("taxonomies", V.pick_instance),
        ("generated", lambda d: (V.TYPE_VALIDATOR, lambda d: d.get("resource_type"), V.check_ownership_declaration)),
        ("classes", lambda d: (V.CLASS_VALIDATOR, lambda d: d.get("resource_type"), V.check_class_record)),
    ]:
        lines, counts[kind] = validated(kind, reg / kind, pick)
        out += lines
    walks = yaml.safe_load(open(reg / "walks.yaml", encoding="utf-8"))
    out += [f"walks walks.yaml: {e.message[:200]}" for e in V._validator("walk-registry.schema.json").iter_errors(walks)]
    counts["walks"] = 1
    import json
    ours = set(json.load(open(ROOT / "registry" / "common-elements.schema.json"))["$defs"]["edge_type"]["enum"])
    theirs = yaml.safe_load(open(reg / "edge-types.yaml", encoding="utf-8")).get("edge_types") or []
    walk_here = {e["edge_type"]: e.get("walk") for e in
                 yaml.safe_load(open(ROOT / "registry" / "edge-types.yaml", encoding="utf-8"))["edge_types"]}
    for e in theirs:
        t = e["edge_type"]
        if t not in ours:
            out.append(f"edge-types edge-types.yaml: upstream edge type {t!r} is not an edge type here")
        elif e.get("walk") != walk_here.get(t):
            out.append(f"edge-types edge-types.yaml: {t} walks {walk_here.get(t)} here, {e.get('walk')} upstream")
    counts["edge types"] = len(theirs)
    res = conformance.run(conformance.load_tree([str(reg / "examples")]))
    out += [f"conformance {pathlib.Path(w).name}: {r} {d[:200]}" for r, w, d in res["failures"]]
    counts["records judged by conformance"] = len(conformance.load_tree([str(reg / "examples")]))
    return out, counts, rewritten


def main():
    ref = next((a for a in sys.argv[1:] if not a.startswith("-")), "up/main")
    with tempfile.TemporaryDirectory() as tmp:
        if not export(ref, tmp):
            print(f"ERROR: cannot read upstream at {ref!r}; refusing to pass with nothing compared")
            return 2
        lines, counts, rewritten = failures(pathlib.Path(tmp))
    hits, fails = {name: rewritten.get(name, 0) for name, _, _ in KNOWN}, []
    for line in lines:
        known = next((name for name, _, match in KNOWN if match(line)), None)
        if known:
            hits[known] += 1
        else:
            fails.append(line)
    fails += [f"stale KNOWN entry {name!r}: it matches nothing; remove it" for name, n in hits.items() if not n]
    for f in fails:
        print("FAIL", f[:300])
    for name, why, _ in KNOWN:
        print(f"  known  {hits[name]:3d} document(s) — {name}; {why}")
    read = ", ".join(f"{n} {k}" for k, n in counts.items())
    print(f"upstream-documents: read {read} from {ref}; {sum(hits.values())} document(s) in {len(KNOWN)} known "
          f"break(s); {len(fails)} new")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
