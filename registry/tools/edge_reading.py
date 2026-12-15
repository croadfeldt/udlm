#!/usr/bin/env python3
"""Read a record's edge as the model means it, turning a deprecated form into its new one (row 205).

A record states an edge once, in the form its writer knew. Some forms changed before the next
release, and the old ones stay legal (registry/edge-types.yaml, `deprecated_forms`). Among them:

  - a Machine.VM `depends_on` an IPAddress reads as `binds_to` (row 194);
  - a Machine.VM `references` a VirtualNetwork stays a `references`, so no walk follows it (row 195);
  - `strength: hard | soft` on a `depends_on` reads as `requirement: needs | uses` (row 199).

`read_edge` returns the edge type and requirement the edge means, which walks follow it
(edge-types.yaml `walk`, read per requirement), and a note for each deprecated form it turned.
An edge that states no requirement takes its class relationship's; an edge the class doesn't
declare reads as `needs` (service-dependencies §4).

    python3 registry/tools/edge_reading.py --self-test
"""
import glob
import json
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_REG = None


def _registry():
    """(edge-types registry, deprecated forms, resource_type -> its compiled depends_on relationships)."""
    global _REG
    if _REG is None:
        edges = yaml.safe_load(open(os.path.join(ROOT, "registry", "edge-types.yaml"), encoding="utf-8"))
        forms = edges.get("deprecated_forms") or {}
        rels = {}
        for p in glob.glob(os.path.join(ROOT, "registry", "generated", "*.json")):
            d = json.load(open(p, encoding="utf-8"))
            if d.get("resource_type"):
                rels[d["resource_type"]] = [r for r in d.get("relationships") or [] if r.get("edge_type") == "depends_on"]
        _REG = (edges, forms, rels)
    return _REG


def _at_or_below(name, cls):
    return bool(name) and (name == cls or name.startswith(cls + "."))


def _class_requirement(holder, edge, target_type, rels):
    own = rels.get(holder) or []
    if edge.get("relation"):
        match = [r for r in own if r.get("name") == edge["relation"]]
    else:
        match = [r for r in own if _at_or_below(target_type, r.get("target"))]
    return match[0].get("requirement") if len(match) == 1 else None


def read_edge(holder, edge, target_type=None):
    """{edge_type, requirement, walk: {needs, dependents}, walked, deprecated: [notes]} for one edge
    on a record of class `holder`. `target_type` is the target's class when the caller knows it."""
    registry, forms, rels = _registry()
    edge_type, deprecated = edge.get("edge_type"), []
    for f in forms.get("edges") or []:
        if (edge_type == f["written"] and _at_or_below(holder, f["declared_on"])
                and _at_or_below(target_type, f["target"])):
            deprecated.append(f"{f['declared_on']} {f['written']} {f['target']} is deprecated; read as "
                              f"{f['reads_as']}. {f['why']}")
            edge_type = f["reads_as"]
            if f.get("requirement") and "requirement" not in edge and "strength" not in edge:
                edge = dict(edge, requirement=f["requirement"])
            break
    requirement = None
    if edge_type == "depends_on":
        requirement = edge.get("requirement")
        if requirement is None and edge.get("strength") in (forms.get("strength") or {}):
            requirement = forms["strength"][edge["strength"]]
            deprecated.append(f"strength: {edge['strength']} is deprecated; read as requirement: {requirement} (row 199)")
        if requirement is None:
            requirement = _class_requirement(holder, edge, target_type, rels) or "needs"
    elif edge_type in ("binds_to", "contained_by"):
        requirement = "needs"                    # always needs (row 199)
    flags = next((e["walk"] for e in registry["edge_types"] if e["edge_type"] == edge_type), {})
    walk = {"needs": bool(flags.get("needs")), "dependents": bool(flags.get("dependents"))}
    if edge_type == "depends_on":                # read per requirement (edge-types.yaml header)
        walk = {"needs": requirement in ("needs", "wants"), "dependents": requirement == "needs"}
    return {"edge_type": edge_type, "requirement": requirement, "walk": walk,
            "walked": walk["needs"] or walk["dependents"], "deprecated": deprecated}


def self_test():
    cases = [
        ("the canonical binds_to is read as written", ("Machine.VM", {"edge_type": "binds_to"}, "IPAddress"),
         {"edge_type": "binds_to", "requirement": "needs", "deprecated": []}),
        ("a VM depends_on an IPAddress reads as binds_to", ("Machine.VM", {"edge_type": "depends_on"}, "IPAddress"),
         {"edge_type": "binds_to", "requirement": "needs"}),
        ("a Workload depends_on an IPAddress is not turned", ("Workload", {"edge_type": "depends_on"}, "IPAddress"),
         {"edge_type": "depends_on", "deprecated": []}),
        ("a VM references a VirtualNetwork is not walked",
         ("Machine.VM", {"edge_type": "references"}, "VirtualNetwork"), {"edge_type": "references", "walked": False}),
        ("strength hard reads as needs", ("Workload", {"edge_type": "depends_on", "strength": "hard"}, None),
         {"requirement": "needs"}),
        ("strength soft reads as uses and is not walked",
         ("Workload", {"edge_type": "depends_on", "strength": "soft"}, None), {"requirement": "uses", "walked": False}),
        ("a stated requirement is read as stated",
         ("Workload", {"edge_type": "depends_on", "requirement": "wants"}, None),
         {"requirement": "wants", "walk": {"needs": True, "dependents": False}, "deprecated": []}),
    ]
    bad = 0
    for name, args, want in cases:
        got = read_edge(*args)
        # a case that names no `deprecated` expects the old form to be reported as deprecated
        ok = all(got[k] == v for k, v in want.items()) and ("deprecated" in want or bool(got["deprecated"]))
        bad += not ok
        print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f" — {got}"))
    print(f"edge_reading --self-test: {len(cases)} case(s), {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    sys.exit(__doc__)
