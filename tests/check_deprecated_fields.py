#!/usr/bin/env python3
"""Fields and edges the fork removed from a released class are still accepted (register row 205).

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


def main():
    specs = served()
    bad = 0
    cases = [(n, lambda c=c, f=f, v=v: field_case(c, f, v)) for n, c, f, v in FIELD_CASES]
    cases.append(("IPAddressPool subnet edge stays optional (0..1)", lambda: subnet_case(specs)))
    for name, run in cases:
        problems = run()
        bad += bool(problems)
        print(("  ok   " if not problems else "  FAIL ") + name + ("" if not problems else f" — {'; '.join(problems)[:300]}"))
    print(f"deprecated fields: {len(cases)} must-accept case(s), {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
