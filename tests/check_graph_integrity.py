#!/usr/bin/env python3
"""Graph-integrity gate: the dependency graph is declared one-sided and made two-sided by DERIVATION.
An edge is declared once, on the dependent (entity-relationships.md §2.1); the reverse is
not stored, it is computed by inverting the edge (registry/edge-types.yaml). For that to be sound,
four things must hold, and this gate enforces them so a one-sided declaration is never a one-sided
*graph*:

  GRAPH-001  every edge type in the vocabulary has an entry in the inverse map, and vice versa,
             so the inverse map can't drift from the allowed edge types. The vocabulary is read
             from its single home (common-elements.schema.json#/$defs/edge_type), itself a proven
             projection of this registry; the schemas that use it $ref that entry.
  GRAPH-002  every relationship edge's `target` resolves to a real node (a resource type or Class).
             A dangling target means the derived inverse would land on nothing: the graph tears.
  GRAPH-003  every declared edge has a defined inverse, so B→A is derivable for every A→B. Reported as
             the two-sided adjacency (declared + derived), proving the graph is navigable both ways.
  GRAPH-004  two classes that each declare a relationship toward the other are reviewed in
             registry/two-way-relationships.yaml. Such a pair is either two different facts or one
             fact stated from both ends, which ERL-002 forbids; only a person can tell, so the gate
             refuses a pair nobody has judged, and a listing the classes no longer match.

The edges are read from the classes (registry/classes/), where they are authored. A run that reads no
edges is refused: it would prove nothing and report success.

Usage: check_graph_integrity.py                      judge the registry
       check_graph_integrity.py --emit               also write the materialized two-sided graph
       check_graph_integrity.py --require-no-same-fact   also refuse a pair listed as `same_fact`
       check_graph_integrity.py --self-test          break the registry in each way above and
                                                     require a refusal
"""
import copy
import glob
import json
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "registry", "tools"))
import refstore  # the vocabulary's single home


import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TWO_WAY = os.path.join("registry", "two-way-relationships.yaml")
VERDICTS = ("different_facts", "same_fact")


def load(p):
    t = open(p, encoding="utf-8").read()
    return (yaml.safe_load(t) if p.endswith((".yaml", ".yml")) else json.loads(t)) or {}


def read_classes():
    """Every Class is a node. Return {resource_type: {"parent": ..., "relationships": [...]}}, the
    relationships being the ones that class itself authors (an inherited one is its parent's)."""
    classes = {}
    for p in glob.glob(os.path.join(ROOT, "registry", "classes", "**", "*.yaml"), recursive=True):
        d = load(p)
        if d.get("record_type") == "class":
            classes[d["resource_type"]] = {"parent": d.get("parent"),
                                           "relationships": d.get("relationships") or []}
    return classes


def resolves(target, nodes):
    """A target resolves to an exact node, or to a family (single-segment target matching the first
    segment of some multi-segment node, e.g. `Machine` for `Machine.VM`)."""
    if target in nodes:
        return True
    if "." not in target:
        return any(n.split(".")[0] == target for n in nodes)
    return False


def lineage(name, classes):
    """The class and every ancestor it inherits from, nearest first."""
    out, seen = [], set()
    while name and name not in seen:
        seen.add(name)
        out.append(name)
        name = (classes.get(name) or {}).get("parent")
    return out


def reaches(target, cls, classes):
    """An edge to `target` can land on a record of `cls`: they are the same class, or one inherits
    from the other. A record of Machine.VM is a record of Machine, so an edge to either reaches it."""
    return target in lineage(cls, classes) or cls in lineage(target, classes)


def edge_key(declared_on, rel):
    """One authored relationship as the listing states it."""
    key = {"declared_on": declared_on, "edge_type": rel.get("edge_type"), "target": rel.get("target")}
    if rel.get("name"):
        key["relation"] = rel["name"]
    return key


def sort_key(k):
    return (k["declared_on"], k["edge_type"] or "", k.get("relation") or "", k["target"] or "")


def two_way_pairs(classes):
    """{(A, B): [relationships]} for every two classes that each author a relationship that reaches
    the other. A and B are sorted, and a class never pairs with itself or its own lineage: a Location
    inside a Location is one fact declared once."""
    pairs = {}
    names = sorted(classes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if b in lineage(a, classes) or a in lineage(b, classes):
                continue
            a_to_b = [r for r in classes[a]["relationships"] if r.get("target") and reaches(r["target"], b, classes)]
            b_to_a = [r for r in classes[b]["relationships"] if r.get("target") and reaches(r["target"], a, classes)]
            if a_to_b and b_to_a:
                pairs[(a, b)] = sorted([edge_key(a, r) for r in a_to_b] + [edge_key(b, r) for r in b_to_a],
                                       key=sort_key)
    return pairs


def judge_two_way(classes, listing, require_no_same_fact=False):
    """GRAPH-004. Returns (failures, same_fact_pairs)."""
    fails, same = [], []
    found = two_way_pairs(classes)
    listed = {}
    for n, entry in enumerate(listing.get("pairs") or []):
        between = entry.get("between")
        if not (isinstance(between, list) and len(between) == 2):
            fails.append(f"GRAPH-004: {TWO_WAY} pairs[{n}] needs `between` naming exactly two classes")
            continue
        pair = tuple(sorted(between))
        if pair in listed:
            fails.append(f"GRAPH-004: {TWO_WAY} lists {pair[0]} and {pair[1]} twice")
            continue
        listed[pair] = entry
        if entry.get("verdict") not in VERDICTS:
            fails.append(f"GRAPH-004: {pair[0]} and {pair[1]} need a `verdict`, one of {', '.join(VERDICTS)}")
        if not str(entry.get("reason") or "").strip():
            fails.append(f"GRAPH-004: {pair[0]} and {pair[1]} need a `reason`: what each end states")
    for pair, rels in sorted(found.items()):
        if pair not in listed:
            fails.append(f"GRAPH-004: {pair[0]} and {pair[1]} each declare a relationship toward the other "
                         f"and nobody has judged the pair. If they state one fact from both ends, remove "
                         f"one end (ERL-002; entity-relationships.md §2.1 says which). If they are two facts, list the pair in "
                         f"{TWO_WAY}")
            continue
        stated = sorted(listed[pair].get("relationships") or [], key=sort_key)
        if stated != rels:
            fails.append(f"GRAPH-004: the relationships between {pair[0]} and {pair[1]} changed since the "
                         f"pair was judged. Judge it again and restate them in {TWO_WAY}; the classes "
                         f"now declare {json.dumps(rels)}")
    for pair, entry in sorted(listed.items()):
        if pair not in found:
            fails.append(f"GRAPH-004: {TWO_WAY} lists {pair[0]} and {pair[1]}, which no longer declare "
                         f"relationships toward each other. Remove the entry")
        elif entry.get("verdict") == "same_fact":
            same.append(pair)
            if require_no_same_fact:
                fails.append(f"GRAPH-004: {pair[0]} and {pair[1]} state one fact from both ends (ERL-002)")
    return fails, same


def judge(classes, inv, schema_enum, listing, require_no_same_fact=False):
    """Run every check. Returns (failures, two_sided adjacency, same_fact pairs)."""
    nodes = set(classes)
    edges = [(name, r.get("edge_type"), r.get("target"))
             for name, c in sorted(classes.items()) for r in c["relationships"]]
    fails = []
    if not edges:
        fails.append("GRAPH-002: read no relationship edges from registry/classes/. The classes moved or "
                     "the reader broke; passing here would prove nothing")

    # GRAPH-001: registry ⟷ schema enum, no drift
    if set(inv) != schema_enum:
        fails.append(f"GRAPH-001: edge-types.yaml {sorted(inv)} != schema edge_type enum "
                     f"{sorted(schema_enum)}: the inverse map has drifted from the allowed edge types")

    # GRAPH-002 + GRAPH-003: targets resolve, inverses derivable; build the two-sided adjacency
    two_sided = []
    for src, et, tgt in edges:
        if et not in inv:
            fails.append(f"GRAPH-003: {src} declares edge_type {et!r} with no inverse in edge-types.yaml")
            continue
        if not tgt or not resolves(tgt, nodes):
            fails.append(f"GRAPH-002: {src} --{et}--> {tgt!r} target does not resolve to any resource "
                         f"type or Class; a dangling edge tears the derived graph")
            continue
        two_sided.append((src, et, tgt))                 # declared A --et--> B
        two_sided.append((tgt, inv[et], src))            # derived  B --inv--> A

    more, same = judge_two_way(classes, listing, require_no_same_fact)
    return fails + more, two_sided, same


def self_test():
    """Break a small registry in each way the gate claims to catch, and require a refusal."""
    inv = {"depends_on": "required_by", "references": "referenced_by",
           "contained_by": "contains", "binds_to": "bound_by"}
    enum = set(inv)
    base = {
        "Machine": {"parent": None, "relationships": []},
        "Machine.VM": {"parent": "Machine", "relationships": [
            {"edge_type": "depends_on", "target": "Volume", "name": "disk"}]},
        "Volume": {"parent": None, "relationships": [
            {"edge_type": "references", "target": "Machine", "name": "realizes_disk"}]},
        "Location": {"parent": None, "relationships": [
            {"edge_type": "contained_by", "target": "Location", "name": "located_in"}]},
    }
    judged = {"pairs": [{
        "between": ["Machine.VM", "Volume"], "verdict": "same_fact", "reason": "one disk, both ends",
        "relationships": [
            {"declared_on": "Machine.VM", "edge_type": "depends_on", "relation": "disk", "target": "Volume"},
            {"declared_on": "Volume", "edge_type": "references", "relation": "realizes_disk", "target": "Machine"},
        ]}]}

    def run(classes=base, listing=judged, inv_=inv, strict=False):
        return judge(classes, inv_, enum, listing, strict)[0]

    def changed(fn):
        c, l = copy.deepcopy(base), copy.deepcopy(judged)
        fn(c, l)
        return c, l

    cases = []  # (what, failures, the text a correct refusal carries, or None when it must pass)
    cases.append(("a judged pair passes, reached through the VM's parent class", run(), None))
    cases.append(("a pair nobody judged", run(listing={"pairs": []}), "nobody has judged"))
    c, l = changed(lambda c, l: c["Volume"]["relationships"].append(
        {"edge_type": "depends_on", "target": "Machine.VM"}))
    cases.append(("a relationship added after the pair was judged", run(c, l), "changed since"))
    c, l = changed(lambda c, l: c["Volume"].update(relationships=[]))
    cases.append(("a listing the classes no longer match", run(c, l), "no longer declare"))
    c, l = changed(lambda c, l: l["pairs"][0].update(reason=" "))
    cases.append(("a verdict with no reason", run(c, l), "need a `reason`"))
    c, l = changed(lambda c, l: l["pairs"][0].update(verdict="fine"))
    cases.append(("a verdict outside the two allowed", run(c, l), "need a `verdict`"))
    cases.append(("one fact from both ends, under --require-no-same-fact", run(strict=True), "from both ends"))
    cases.append(("a registry with no edges", run({"Machine": {"parent": None, "relationships": []}},
                                                 {"pairs": []}), "read no relationship edges"))
    c, l = changed(lambda c, l: c["Location"]["relationships"].append(
        {"edge_type": "contained_by", "target": "Rack"}))
    cases.append(("a target that is no class", run(c, l), "GRAPH-002"))
    c, l = changed(lambda c, l: c["Location"]["relationships"].append(
        {"edge_type": "contains", "target": "Machine"}))
    cases.append(("a stored inverse", run(c, l), "GRAPH-003"))
    cases.append(("an inverse map that drifted", run(inv_={"depends_on": "required_by"}), "GRAPH-001"))

    bad = 0
    for what, fails, want in cases:
        ok = (not fails) if want is None else any(want in f for f in fails)
        bad += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} {what}")
        if not ok:
            for f in fails or ["(no failure reported)"]:
                print(f"         {f}")
    print(f"check_graph_integrity --self-test: {len(cases)} case(s) tried, {bad} failure(s)")
    return 1 if bad else 0


def main():
    if "--self-test" in sys.argv:
        return self_test()
    reg = load(os.path.join(ROOT, "registry", "edge-types.yaml"))
    inv = {e["edge_type"]: e["inverse"] for e in reg.get("edge_types", [])}
    # The vocabulary's single home (common-elements.schema.json#/$defs/edge_type), not the schema
    # that happens to use it: resource-type-spec.schema.json $refs that entry, so reaching in by
    # literal path would read a $ref node and find no enum at all.
    schema_enum = set(refstore.vocabulary("edge_type"))
    classes = read_classes()
    listing = load(os.path.join(ROOT, TWO_WAY))
    fails, two_sided, same = judge(classes, inv, schema_enum, listing,
                                   "--require-no-same-fact" in sys.argv)

    if "--emit" in sys.argv and not fails:
        out = os.path.join(ROOT, "registry", "generated", "dependency-graph.json")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump({"nodes": sorted(classes),
                   "edges": [{"from": a, "edge": e, "to": b} for a, e, b in sorted(two_sided)]},
                  open(out, "w"), indent=2)
        print(f"wrote {os.path.relpath(out, ROOT)}")

    for f in fails:
        print("FAIL [" + f)
    for a, b in same:
        print(f"note: {a} and {b} state one fact from both ends (ERL-002); listed, not yet settled")
    declared = len(two_sided) // 2
    print(f"{len(classes)} nodes, {declared} declared edge(s) → {len(two_sided)} two-sided (declared+derived); "
          f"{len(listing.get('pairs') or [])} two-way pair(s) judged, {len(same)} of them one fact from "
          f"both ends; {len(fails)} integrity violation(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
