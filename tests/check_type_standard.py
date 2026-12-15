#!/usr/bin/env python3
"""Rule-36 base-standard gates (G1/G2/G3/G5/G6 from the 2026-07-25 fleet review) with a
baseline ratchet: violations listed in tests/type-standard-baseline.yaml are the known
burn-down set (reported as WARN); any violation NOT in the baseline is a regression and
fails CI. Shrink the baseline with every fix-wave PR; never grow it.

  G1 outputs-nonempty   realizable type (family Resource|Process) declares >=1 output OR sets
                        `outputs_exempt` with a reason (row 136: outputs are declared or exempt)
  G2 target-exists      every relationships[].target resolves to a registered resource_type
  G3 reference-lint     *_ref spec properties, at any depth, are URF references (format:
                        udlm-ref-url or udlm-filter-url) or a declared location (format: uri or
                        uri-reference), never an unconstrained bare string (row 101)
  G5 adopts-parity      adoption claims in prose require adopts[] entries (structured half of
                        check_standards_registered). A claim is an adoption token, or the name of
                        any standard some class adopts (row 100). A description that names a
                        standard only as an example says so with an "adopts-exempt:" note.
  G6 property-strict    schema-authoring keys inside spec.properties subtrees come from the JSON
                        Schema keyword allowlist (catches mangled keys that are legal-but-wrong)

G9 enum-casing: an enum value UDLM mints is snake_case; a value copied from an adopted standard
keeps its casing only under an `x-standard: "<standard>:<where>"` naming a standard the class adopts
(naming-conventions §4, row 103).

G7 context-present (rule 36(l)) rides the same ratchet. G4 (every spec carries a valid worked
example) is enforced by tests/check_spec_examples.py.

G8 no-absolute-ref: a spec holds no absolute `$ref` (http or https), only relative sibling refs.
Validation must never depend on the network.
"""
import glob
import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TYPES = os.path.join(ROOT, "registry", "resource-types")
BASELINE = os.path.join(ROOT, "tests", "type-standard-baseline.yaml")

SCHEMA_KEYWORDS = {
    "type", "description", "enum", "const", "default", "pattern", "format", "items",
    "properties", "additionalProperties", "required", "oneOf", "anyOf", "allOf", "not",
    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "minLength", "maxLength",
    "minItems", "maxItems", "uniqueItems", "propertyNames", "patternProperties", "$ref",
    "title", "examples", "deprecated", "readOnly", "sensitive", "x-udlm", "x-extensible-enum", "x-standard",
    "target",
}
ADOPT_TOKENS = re.compile(r"\bADOPT\b|\badopts\b|\bOCI\b|\bpurl\b|\bSPDX\b|\bCycloneDX\b|\bOSV\b|\bCVSS\b|\bRedfish\b|\bSCIM\b|\bTOSCA\b", re.I)


def load_types():
    out = {}
    for f in sorted(glob.glob(os.path.join(TYPES, "**", "*.json"), recursive=True)
                    + glob.glob(os.path.join(TYPES, "**", "*.yaml"), recursive=True)
                    + glob.glob(os.path.join(ROOT, "registry", "generated", "*.json"))):
        with open(f, encoding="utf-8") as fh:
            out[f] = json.load(fh) if f.endswith(".json") else yaml.safe_load(fh)
    return out


def walk_props(node, path, hits):
    if not isinstance(node, dict):
        return
    for k, v in node.items():
        if k in ("properties", "patternProperties") and isinstance(v, dict):
            for pk, pv in v.items():
                walk_props(pv, f"{path}.{pk}", hits)
        elif k == "items" and isinstance(v, dict):
            walk_props(v, path + "[]", hits)
        elif k in ("oneOf", "anyOf", "allOf") and isinstance(v, list):
            for i, sub in enumerate(v):
                walk_props(sub, path, hits)
        elif k not in SCHEMA_KEYWORDS:
            hits.append((path, k))


SNAKE = re.compile(r"^[a-z0-9]+(_[a-z0-9]+)*$")


def enum_casing(node, adopted, prefix=""):
    """(path, problem) for enum values that are not snake_case and not covered by an x-standard
    naming an adopted standard."""
    out = []
    if isinstance(node, dict):
        values = node.get("enum")
        if isinstance(values, list):
            bad = [v for v in values if isinstance(v, str) and not SNAKE.match(v)]
            marker = node.get("x-standard")
            standard = marker.split(":", 1)[0] if isinstance(marker, str) else None
            if bad and standard not in adopted:
                why = (f"x-standard names {standard!r}, which the class does not adopt" if marker
                       else "not snake_case and no x-standard marks it as adopted")
                out.append((prefix or "/", f"{bad} — {why}"))
        for k, v in node.items():
            if k in ("enum", "examples", "default", "const"):
                continue
            out += enum_casing(v, adopted, f"{prefix}.{k}" if prefix else k)
    elif isinstance(node, list):
        for v in node:
            out += enum_casing(v, adopted, prefix)
    return out


def bare_refs(node, prefix=""):
    """Dot paths of *_ref string properties, at any depth, that are not a reference shape."""
    out = []
    if not isinstance(node, dict):
        return out
    for k, v in (node.get("properties") or {}).items():
        if not isinstance(v, dict):
            continue
        # every *_ref, whatever its declared type: an object-shaped one is the pre-URF form row 101 removed,
        # and the regression G3 most needs to catch (#383)
        if k.endswith("_ref") and not is_reference_shape(v):
            out.append(prefix + k)
        out += bare_refs(v, prefix + k + ".")
        if isinstance(v.get("items"), dict):
            out += bare_refs(v["items"], prefix + k + "[].")
    return out


REFERENCE_DEFS = {"/$defs/Reference", "/$defs/data_reference", "/$defs/network_zone_ref", "/$defs/network_tier_ref"}


def is_reference_shape(prop):
    """A reference is a URF string (common-elements §2.5 / identifier-scheme §9): the property
    either declares `format: udlm-ref-url` directly or $refs a definition that does."""
    if not isinstance(prop, dict):
        return False
    if prop.get("format") in ("udlm-ref-url", "udlm-filter-url", "uri", "uri-reference"):
        return True
    # a $ref counts only when it lands on a reference definition; a $ref to anything else (an object shape,
    # a quantity) is not a reference just because it is a $ref (#383)
    if isinstance(prop.get("$ref"), str):
        return prop["$ref"].split("#")[-1] in REFERENCE_DEFS
    for key in ("oneOf", "anyOf"):
        if isinstance(prop.get(key), list) and prop[key]:
            return all(is_reference_shape(b) for b in prop[key])
    return False


def self_test():
    """G3 must fire on both shapes #383 found it blind to, and pass a real reference; a lint that can't fail
    proves only that the YAML parsed."""
    spec = {"properties": {
        "old_ref": {"type": "object", "properties": {"uuid": {"type": "string"}}},       # the pre-URF object form
        "size_ref": {"$ref": "../common-elements.schema.json#/$defs/quantity"},           # a $ref, but not to a reference
        "nested": {"type": "array", "items": {"properties": {"inner_ref": {"type": "string"}}}},  # bare string in items
        "good_ref": {"$ref": "../common-elements.schema.json#/$defs/Reference"},
        "url_ref": {"type": "string", "format": "udlm-ref-url"},
        "either_ref": {"oneOf": [{"$ref": "#/$defs/Reference"}, {"type": "string", "format": "udlm-ref-url"}]}}}
    got = sorted(bare_refs(spec))
    want = ["nested[].inner_ref", "old_ref", "size_ref"]
    if got != want:
        sys.exit(f"self-test: G3 flagged {got}, expected {want}")


def main():
    self_test()
    types = load_types()
    registered = {d.get("resource_type") for d in types.values() if isinstance(d, dict)}
    # Class names of ANY tier are legal relationship targets: an edge to a category base
    # (e.g. Job -> Automation) is POLYMORPHIC — "any member of the category" (the
    # executes_definition case). Bases aren't served specs, but they are addressable targets.
    standards = set()  # every standard some class adopts: naming one in prose is an adoption claim (G5)
    adopted_by = {}    # class -> standards it or any Type beneath it adopts (a Type's adoption serves its Base)
    for cp in glob.glob(os.path.join(ROOT, "registry", "classes", "**", "*.yaml"), recursive=True):
        cd = yaml.safe_load(open(cp, encoding="utf-8")) or {}
        if cd.get("record_type") == "class":
            registered.add(cd.get("resource_type"))
            mine = {a["standard"] for a in cd.get("adopts") or [] if a.get("standard")}
            standards |= mine
            rt_name = cd.get("resource_type") or ""
            for i in range(len(rt_name.split("."))):
                adopted_by.setdefault(".".join(rt_name.split(".")[:i + 1]), set()).update(mine)
    adopted_names = re.compile("|".join(r"\b" + re.escape(n) + r"\b" for n in sorted(standards, key=len, reverse=True)) or r"(?!)")
    baseline = {}
    if os.path.exists(BASELINE):
        baseline = yaml.safe_load(open(BASELINE, encoding="utf-8")) or {}
    known = {(v["gate"], v["type"], v["item"]) for v in baseline.get("known", [])}

    found = []  # (gate, resource_type, item, detail)
    for f, d in types.items():
        if not isinstance(d, dict):
            continue
        rt = d.get("resource_type", os.path.basename(f))
        fam = d.get("family")
        spec = d.get("spec", {}) or {}
        desc_all = json.dumps(d)

        # G1
        outputs = d.get("outputs")
        n_out = len(outputs) if isinstance(outputs, dict) else (len(outputs) if isinstance(outputs, list) else 0)
        exempt = d.get("outputs_exempt")
        if fam in ("Resource", "Process") and n_out == 0 and not exempt:
            found.append(("G1", rt, "outputs", "realizable type declares neither outputs nor outputs_exempt (row 136)"))
        if n_out and exempt:
            found.append(("G1", rt, "outputs", "declares outputs and outputs_exempt; it is one or the other"))

        # G2
        for r in d.get("relationships", []) or []:
            tgt = r.get("target")
            if tgt and tgt not in registered and not tgt.endswith("*"):
                found.append(("G2", rt, tgt, "relationships[].target is not a registered resource_type"))

        # G3 — at any depth: a nested *_ref (placement.location_ref, env[].value_from.credential_ref)
        # escaped a top-level-only check until row 101
        for path in bare_refs(spec):
            found.append(("G3", rt, path, "bare-string *_ref — declare format: udlm-ref-url (identifier-scheme §9)"))

        # G8: no absolute $refs — validation must never depend on the network. Relative
        # sibling refs only. Found live twice (ResourceQuota, then the VM's
        # networks.network_ref hiding in an optional branch the fuzz synthesizer never
        # reaches).
        for m in re.finditer(r'"\$ref"\s*:\s*"(https?://[^"]+)"', json.dumps(d)):
            found.append(("G8", rt, m.group(1)[:60], "absolute $ref — use a relative sibling ref"))

        # G9 — enum casing (naming-conventions §4)
        adopted = {a.get("standard") for a in d.get("adopts") or [] if isinstance(a, dict)}
        for path, problem in enum_casing(spec, adopted):
            found.append(("G9", rt, path, problem))

        # G5
        meta_desc = (d.get("metadata", {}) or {}).get("description", "") or d.get("description", "") or ""
        named = ADOPT_TOKENS.search(meta_desc) or adopted_names.search(meta_desc)
        if named and not (d.get("adopts") or []) and "adopts-exempt:" not in meta_desc:
            found.append(("G5", rt, "adopts[]", f"prose names {named.group(0)!r}; adopts[] is empty"))
        # G5, widened (#646): the Base-test sentence names the standards the Base stands on (CLS-002); at least
        # one of them must be adopted, by the class or a Type beneath it. A class that adopts something else
        # (KubernetesCluster adopted only cost standards) passed the empty-adopts check above.
        bt = re.search(r"Base test \(CLS-002\):(.*?\.)(?:\s+[A-Z]|$)", meta_desc, re.S)
        if bt and "adopts-exempt:" not in meta_desc:
            cited = {m.group(0) for m in adopted_names.finditer(bt.group(1))}
            held = adopted_by.get(rt, set())
            if cited and not any(c == a or c in a or a in c for c in cited for a in held):
                found.append(("G5", rt, "base-test", f"Base test cites {sorted(cited)}; none is adopted by the class or its Types"))

        # G7 — plain-English context present (rule 36(l))
        if not d.get("context"):
            found.append(("G7", rt, "context", "no plain-English context block (purpose/plain_description/use_when)"))

        # G6
        bad = []
        for pk, pv in (spec.get("properties") or {}).items():
            walk_props(pv, pk, bad)
        for path, key in bad:
            found.append(("G6", rt, f"{path}:{key}", "unknown schema-authoring key inside a property object"))

    regressions = [v for v in found if (v[0], v[1], v[2]) not in known]
    burned = [k for k in known if k not in {(v[0], v[1], v[2]) for v in found}]
    for g, rt, item, detail in sorted(found):
        tag = "WARN(baseline)" if (g, rt, item) in known else "FAIL(new)"
        print(f"{tag} [{g}] {rt} :: {item} — {detail}")
    for g, rt, item in sorted(burned):
        print(f"STALE-BASELINE [{g}] {rt} :: {item} — fixed; remove from tests/type-standard-baseline.yaml")
    print(f"\n{len(found)} violation(s): {len(found)-len(regressions)} baselined, {len(regressions)} NEW; {len(burned)} baseline entr(y|ies) now stale")
    if "--require-empty-baseline" in sys.argv and known:
        print("TRIPWIRE: the baseline is non-empty — the burn-down is owed (scheduled check; "
              "per-PR runs allow ruled baselines for new-gate rollouts only)")
        return 1
    return 1 if regressions or burned else 0


if __name__ == "__main__":
    sys.exit(main())
