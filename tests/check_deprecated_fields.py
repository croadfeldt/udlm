#!/usr/bin/env python3
"""What upstream released is still accepted: fields, edges and spellings (register row 205).

Upstream released these. A record written to upstream's class must still validate on the fork, or
the next cut is a major. So each removal waits for the major bundle (croadfeldt/udlm#72): the old
field comes back as an optional field marked deprecated, and the new form stays canonical.

  TestEvidence.VulnerabilityCheck `vex_statement_ref`  (row 193: the statement names its evidence)
  VexStatement `document_url`                           (row 179)
  Vulnerability `affected_ranges`                       (row 179: `applicability` replaces it)
  IPAddressPool `subnet` edge                           (row 193 made it 1..1; upstream released 0..1)
  VexStatement `source`                                 (row 179 added it as required; upstream has none)

A field case takes the class's own spec example, adds the old field, and judges it with the payload
validator the conformance suite uses for the served class. It must draw no finding.
The edge case reads the served spec: a pool without a subnet must stay legal.

Two rules the fork tightened before row 205 are relaxed the same way (Chris, 2026-12-15):

  A `mac` / `gateway_mac` correlation id   any spelling is accepted: colons, hyphens or twelve hex digits,
                                           any case. A reader compares it in canonical form, lowercase
                                           with colons (registry/tools/natural_key.py). RHY-009, row 191.
  A class's `depends_on` relationship      may leave `requirement` out; it means `needs`, the default.
                                           Stating it stays the canonical form, and the fork's own
                                           classes all state it. Row 199.

The removed contained_by edges are cases in tests/check_deprecated_edge_forms.py.

Exit 0 = every case is accepted.
"""
import copy
import json
import os
import sys
import warnings

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
EX = os.path.join(ROOT, "registry", "examples")
GEN = os.path.join(ROOT, "registry", "generated")

FIELD_CASES = [
    ("TestEvidence.VulnerabilityCheck vex_statement_ref", "knowledge/test-evidence/vulnerability-check/_base.yaml",
     "vex_statement_ref", "estate/cexample/knowledge/vex-statement/cve-2024-33664-python-jose-3-4-0"),
    ("VexStatement document_url", "knowledge/vex-statement/_base.yaml",
     "document_url", "https://example.org/vex/cve-2024-33664.openvex.json"),
    ("Vulnerability affected_ranges", "knowledge/vulnerability/_base.yaml", "affected_ranges", [">=0 <3.4.0"]),
    # Upstream's VexStatement has no `source`; a statement written to it must stay valid. None = leave the field out.
    ("VexStatement without source", "knowledge/vex-statement/_base.yaml", "source", None),
]


def served():
    out = {}
    for f in os.listdir(GEN):
        if f.endswith(".json"):
            d = json.load(open(os.path.join(GEN, f), encoding="utf-8"))
            if isinstance(d, dict) and d.get("resource_type"):
                out[d["resource_type"]] = d
    return out


def field_case(class_file, field, value):
    """The class's own spec example plus the old field, judged by the validator conformance uses for a payload."""
    import conformance
    warnings.filterwarnings("ignore")
    cls = yaml.safe_load(open(os.path.join(ROOT, "registry", "classes", class_file), encoding="utf-8"))
    cv = conformance.class_validators()
    if cls["resource_type"] not in cv:
        return [f"{cls['resource_type']} is not served"]
    fields = copy.deepcopy(cls["spec_examples"][0])
    problems = [f"the spec example itself: {e.message[:120]}" for e in cv[cls["resource_type"]][1].iter_errors(fields)]
    if problems:
        return problems
    if value is None:
        fields.pop(field, None)
    else:
        fields[field] = value
    return [f"fields/{'/'.join(map(str, e.path))}: {e.message[:200]}" for e in cv[cls["resource_type"]][1].iter_errors(fields)]


def subnet_case(specs):
    rels = [r for r in specs["IPAddressPool"].get("relationships", []) if r.get("name") == "subnet"]
    if not rels:
        return ["IPAddressPool serves no subnet edge"]
    card = rels[0].get("cardinality", "0..n")
    return [] if card.startswith("0..") else [f"subnet edge is {card}; upstream released 0..1, so a pool without one must stay legal"]


MAC_RECORD = os.path.join(ROOT, "registry", "examples", "example-vm-app02-discovered-record.yaml")
MAC_SPELLINGS = ["52:54:00:AB:12:37", "52-54-00-ab-12-37", "525400AB1237", "52:54:00:ab:12:37"]


def mac_case():
    """A discovered record keyed by one MAC in each spelling validates, and each reads as one canonical key."""
    sys.path.insert(0, os.path.join(ROOT, "registry", "tools"))
    import validate as V
    rec = next(d for d in yaml.safe_load_all(open(MAC_RECORD, encoding="utf-8")) if isinstance(d, dict))
    problems = []
    for spelling in MAC_SPELLINGS:
        r = copy.deepcopy(rec)
        r["correlation_ids"] = [{"scheme": "mac", "value": spelling}, {"scheme": "gateway_mac", "value": spelling}]
        problems += [f"{spelling}: {e.message[:120]}" for e in V.STATE_RECORD_VALIDATOR.iter_errors(r)]
    try:
        import natural_key
        keys = {natural_key.canonical("mac", s) for s in MAC_SPELLINGS}
        if keys != {"52:54:00:ab:12:37"}:
            problems.append(f"the spellings read as {sorted(keys)}, not one canonical key")
    except ImportError as e:
        problems.append(f"no canonical reader: {e}")
    return problems


def requirement_case():
    """A class depends_on with no `requirement`, as upstream's classes write it, validates as a class file and as
    a served spec; and every class the fork authors still states it."""
    sys.path.insert(0, os.path.join(ROOT, "registry", "tools"))
    import validate as V
    problems = []
    cls = yaml.safe_load(open(os.path.join(ROOT, "registry", "classes", "resource", "services", "workload", "_base.yaml"),
                              encoding="utf-8"))
    spec = json.load(open(os.path.join(GEN, "workload.json"), encoding="utf-8"))
    for doc, validator, what in ((cls, V.CLASS_VALIDATOR, "class file"), (spec, V.TYPE_VALIDATOR, "served spec")):
        doc = copy.deepcopy(doc)
        dropped = [r.pop("requirement") for r in doc.get("relationships") or [] if r.get("edge_type") == "depends_on"
                   and "requirement" in r]
        if not dropped:
            problems.append(f"Workload {what} has no depends_on to strip; the case proves nothing")
        problems += [f"{what}: {e.message[:120]}" for e in validator.iter_errors(doc)]
    import glob
    for path in glob.glob(os.path.join(ROOT, "registry", "classes", "**", "*.yaml"), recursive=True):
        d = yaml.safe_load(open(path, encoding="utf-8")) or {}
        for r in d.get("relationships") or []:
            if r.get("edge_type") == "depends_on" and "requirement" not in r:
                problems.append(f"{os.path.relpath(path, ROOT)}: a fork class leaves `requirement` out; state it")
    return problems


def main():
    specs = served()
    bad = 0
    cases = [(n, lambda c=c, f=f, v=v: field_case(c, f, v)) for n, c, f, v in FIELD_CASES]
    cases.append(("IPAddressPool subnet edge stays optional (0..1)", lambda: subnet_case(specs)))
    cases.append(("a MAC correlation id in any spelling is accepted and read in canonical form", mac_case))
    cases.append(("a class depends_on without requirement is accepted (needs); the fork's classes state it",
                  requirement_case))
    for name, run in cases:
        problems = run()
        bad += bool(problems)
        print(("  ok   " if not problems else "  FAIL ") + name + ("" if not problems else f" — {'; '.join(problems)[:300]}"))
    print(f"upstream forms: {len(cases)} must-accept case(s), {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
