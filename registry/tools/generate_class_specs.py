#!/usr/bin/env python3
"""Spec generator (ADR-038; conversion executed 2026-08-04 — classes are the sole authored surface): compile each Type Class, and each Base a producer may bind at, into the flat
resource-type-spec shape consumers read today, so Classes are the authoring layer and the flat
specs are generated artifacts (never hand-edited). A Type Class's compiled spec is its own elements
plus every ancestor's, merged under `spec.properties`; `required` is the set of non-optional
elements; a `compilation_provenance` block records the source Classes + versions + this generator's
version (ADR-045 §7), so `--check` verifies the committed artifact by faithful recompilation.

Output: registry/generated/<class name>.json, lower-case (Machine.VM -> machine.vm.json) — validated
against resource-type-spec.schema.json in-process (so a compiled spec is provably a conformant flat
spec). validate.py validates the generated directory too; this generator is what proves each file
matches its class.

  generate_class_specs.py              regenerate + write, print a summary
  generate_class_specs.py --check      regenerate in-memory, diff against committed; nonzero on drift
                                       or on an orphaned spec no class produces (GEN-003)
  generate_class_specs.py --self-test  plant an orphaned spec in a copy of generated/; prove --check
                                       refuses it and a regenerate removes it (GEN-003)
"""
import glob
import json
import os
import sys

import yaml
import pathlib
import sys

from jsonschema import Draft202012Validator, RefResolver

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import served_url  # noqa: E402  the served-URL form, written once (row 190)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refstore

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLASSES = os.path.join(ROOT, "classes")
OUT = os.environ.get("UDLM_GENERATED_DIR") or os.path.join(ROOT, "generated")   # the self-test points this at a copy
GENERATOR_VERSION = "class-spec-gen/1.1.0"
# The ownership declaration (ownership-sharing-allocation §2) rides the compiled spec verbatim.
# Type tier only — schema-enforced — so a Provider Class cannot restate or widen who owns the result.
OWNERSHIP_PASSTHROUGH = ("outputs_exempt", "outputs_closed", "ownership_model", "allocated_from_pool_type", "allocation_produces_type",
                         "publicly_stakeable", "publicly_allocatable")
# Resolved against the shared offline store rather than bare: resource-type-spec.schema.json $refs
# common-elements.schema.json for the vocabularies both share, and a bare validator resolves that by
# attempting a network fetch — a generator that needs DNS is not reproducible.
_SPEC_SCHEMA = json.load(open(os.path.join(ROOT, "resource-type-spec.schema.json")))
SPEC_VALIDATOR = Draft202012Validator(
    _SPEC_SCHEMA,
    resolver=RefResolver(base_uri=pathlib.Path(os.path.join(ROOT, "resource-type-spec.schema.json")).as_uri(),
                         referrer=_SPEC_SCHEMA, store=refstore.build_store()))


_PATHS = {}   # resource_type -> repo-relative source path (the group views say where a class lives)


def load_classes():
    by_name = {}
    for path in sorted(glob.glob(os.path.join(CLASSES, "**", "*.yaml"), recursive=True)):
        doc = yaml.safe_load(open(path, encoding="utf-8")) or {}
        if doc.get("record_type") == "class":
            by_name[doc["resource_type"]] = doc
            _PATHS[doc["resource_type"]] = "registry/" + os.path.relpath(path, ROOT)
    return by_name


def chain(cls, by_name):
    """Ancestors Base→…→self (so a nearer Class's redeclare overrides)."""
    order, seen, cur = [], set(), cls
    stack = []
    while cur and cur["resource_type"] not in seen:
        seen.add(cur["resource_type"])
        stack.append(cur)
        cur = by_name.get(cur.get("parent"))
    return list(reversed(stack))  # Base first


def rel_identity(rel):
    """Relationship identity for the union/redeclare check: the FULL tuple — a name alone is not
    unique (one class legitimately declares runs_on -> Cluster AND runs_on -> BareMetalHost).
    A child's tightening redeclare matches name+structure; retargeting was already forbidden."""
    return (rel.get("name"), rel.get("edge_type"), rel.get("target"), rel.get("target_field"))


def compile_spec(cls, by_name):
    """Compile the FULL definition surface (#323): elements → spec, plus outputs (merged,
    nearer overrides), relationships (union by identity, nearest-class-wins on a legal tightening redeclare — consumer-declared), immutable
    (union, sorted), adopts (union, deduplicated by standard+standard_name, pass-through —
    the class item shape IS adopted_standard_ref), and the Type Class's own context verbatim."""
    props, required, sources = {}, [], []
    outputs, rel_seen = {}, {}
    immutable, adopts, adopts_seen = set(), [], set()
    for c in chain(cls, by_name):
        sources.append({"class": c["resource_type"], "version": c["version"], "uuid": c["uuid"]})
        for el in c.get("elements") or []:
            schema = dict(el.get("schema") or {})
            if el.get("values"):  # governed vocabulary — the compiled property notes its kind (ADR-036/PVD-001)
                note = f"Governed vocabulary `{el['values']['reference_data_type']}` (ADR-038 §2); " \
                       "name-selectable but requirements-authoritative (ADR-036). Profile decides bare-vs-reference."
                if note not in schema.get("description", ""):
                    schema["description"] = (schema.get("description", "") + " " + note).strip()
            if el.get("description") and "description" not in schema:
                schema["description"] = el["description"]
            props[el["element"]] = schema           # nearer Class overrides by name
            if not el.get("optional"):
                if el["element"] not in required:
                    required.append(el["element"])
            elif el["element"] in required:
                required.remove(el["element"])       # a descendant may relax? no — Liskov gate forbids; kept defensive
        for name, out in (c.get("outputs") or {}).items():
            outputs[name] = dict(out)                # nearer Class overrides; Liskov gate enforces refine
        for rel in c.get("relationships") or []:
            ident = rel_identity(rel)                # nearest class wins: a legal redeclare TIGHTENS (gate-enforced)
            rel_seen[ident] = dict(rel)
        immutable.update(c.get("immutable") or [])
        for a in c.get("adopts") or []:
            key = (a.get("standard"), a.get("standard_name"))
            if key not in adopts_seen:
                adopts_seen.add(key)
                adopts.append(dict(a))
    spec = {
        "$id": served_url.served_spec(served_url.spec_segment(cls["conforms_to"]), cls["resource_type"], cls["version"]),
        "conforms_to": cls["conforms_to"],
        "uuid": cls["uuid"],
        "resource_type": cls["resource_type"],
        "version": cls["version"],
        # Row 205: a served spec compiled from any unreleased class is itself unreleased. Its parent's change
        # moves no number here; the cut decides whether this class bumps, by what the change does to it.
        **({"unreleased": True} if any(c.get("unreleased") for c in chain(cls, by_name)) else {}),
        "family": cls["family"],
        "status": cls["status"],
        **({"deprecation": cls["deprecation"]} if cls.get("deprecation") else {}),   # REG-DP-004: the successor rides with the flat spec
        "metadata": {**(cls.get("metadata") or {}),
                     "generated": True,
                     "compilation_provenance": {"generator": GENERATOR_VERSION, "sources": sources}},
        "spec": {"type": "object", "additionalProperties": False,   # the closed-spec norm (SPEC-DESIGN §16)
                 "properties": props, **({"required": sorted(required)} if required else {}),
                 **(cls.get("spec_constraints") or {})},               # cross-element constraints, verbatim (type tier)
        "outputs": outputs,
    }
    if immutable:
        spec["immutable"] = sorted(immutable)
    if rel_seen:
        spec["relationships"] = list(rel_seen.values())
    if adopts:
        spec["adopts"] = adopts
    if cls.get("entity_type"):                       # Knowledge/Access discriminator — pass-through
        spec["entity_type"] = cls["entity_type"]
    for c in chain(cls, by_name):                    # the filing rides with the spec (ADR-082): declared on the
        if c.get("filed_under"):                     # Base, inherited by everything beneath it, identity-excluded
            spec["filed_under"] = list(c["filed_under"])
            break
    if cls.get("context"):                           # type tier only (schema-enforced); copied verbatim
        spec["context"] = cls["context"]
    if cls.get("spec_examples"):                     # rule-36/ADR-055: the worked example rides the compiled spec
        spec["spec"]["examples"] = cls["spec_examples"]
    for k in OWNERSHIP_PASSTHROUGH:                  # type tier only (schema-enforced); the ownership declaration
        if cls.get(k) is not None:                   # is a property of the TYPE, so it rides the compiled spec
            spec[k] = cls[k]
    _canonicalize_refs(spec)                         # generated specs live at a different depth than authored ones:
    return spec                                      # relative refs are rebased to generated/ depth (../../X -> ../X), staying relative per G8


def _canonicalize_refs(node):
    """Rewrite registry-schema $refs to the relative form `../<name>`, because generated/ sits one
    level below registry/ (authored classes sit deeper)."""
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            m = __import__("re").match(r"^(?:\.\./)+([A-Za-z0-9.-]+\.schema\.json(?:#.*)?)$", ref)
            if m:
                node["$ref"] = "../" + m.group(1)   # generated/ sits one level below registry/ (G8: relative refs)
        for v in node.values():
            _canonicalize_refs(v)
    elif isinstance(node, list):
        for v in node:
            _canonicalize_refs(v)


def _standard_filename(resource_type):
    """naming-conventions: files are `category.type.<ext>` — lowercase, dot-joined, PascalCase
    segments rendered kebab-case, with an acronym run merged into the word it leads
    (VirtualMachine -> virtual-machine, IPAddress -> ipaddress, OSPatch -> ospatch, VM -> vm)."""
    import re as _re
    def kebab(seg):
        # words (Upper+lower runs) separate with hyphens: VirtualMachine -> virtual-machine,
        # BareMetalHost -> bare-metal-host. An ACRONYM run merges with what follows, no hyphen
        # (maintainer ruling 2026-08-04): OSPatch -> ospatch, VM -> vm, IPAddress -> ipaddress.
        tokens = _re.findall(r"[A-Z]+(?![a-z])|[A-Z][a-z0-9]*|[0-9]+", seg)
        out = ""
        for i, t in enumerate(tokens):
            if i and not tokens[i - 1].isupper():   # previous token was a word -> hyphen boundary
                out += "-"
            out += t.lower()
        return out or seg.lower()
    return ".".join(kebab(seg) for seg in resource_type.split(".")) + ".json"


def self_test():
    """GEN-003 regression: plant an orphan in a copy of registry/generated; --check must refuse it and a
    normal run must remove it. A gate that stopped refusing turns CI red here."""
    import shutil
    import subprocess
    import tempfile
    global OUT
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "generated")
        shutil.copytree(OUT, copy)
        orphan = os.path.join(copy, "no-such-class.json")
        open(orphan, "w", encoding="utf-8").write("{}\n")
        env = dict(os.environ, UDLM_GENERATED_DIR=copy)
        me = os.path.abspath(__file__)
        r = subprocess.run([sys.executable, me, "--check"], capture_output=True, text=True, env=env)
        if r.returncode == 0 or "FAIL [GEN-003]" not in r.stdout:
            print("FAIL [GEN-SELF] --check accepted an orphaned spec (GEN-003 stopped refusing)")
            return 1
        r = subprocess.run([sys.executable, me], capture_output=True, text=True, env=env)
        if r.returncode != 0 or os.path.exists(orphan):
            print("FAIL [GEN-SELF] a normal run left the orphaned spec in place")
            return 1
    print("self-test OK: an orphaned spec is refused by --check and removed by a regenerate (GEN-003)")
    return 0


def main():
    if "--self-test" in sys.argv:
        return self_test()
    check = "--check" in sys.argv
    by_name = load_classes()
    has_children = {n: any(c.get("parent") == n for c in by_name.values()) for n in by_name}
    # served classes: every type tier + every Base that may be ordered at (CLS-002 (c): a producer
    # bound at a Type accepts an order at the Base above it, so the Base needs a flat spec to
    # validate that order's fields). A folder — `instantiable: false`, CLS-003 — is never served.
    types = {n: c for n, c in by_name.items()
             if c.get("class") == "type" or (c.get("class") == "base" and c.get("instantiable") is not False)}
    os.makedirs(OUT, exist_ok=True)
    drift, n = [], 0
    for name, cls in sorted(types.items()):
        n += 1
        spec = compile_spec(cls, by_name)
        errs = sorted(SPEC_VALIDATOR.iter_errors(spec), key=lambda e: list(e.path))
        if errs:
            print(f"FAIL [GEN-002] {name}: compiled spec is not a conformant resource-type-spec:")
            for e in errs[:5]:
                print("   - " + "/".join(str(p) for p in e.path) + ": " + e.message)
            drift.append(name); continue
        text = json.dumps(spec, indent=2, ensure_ascii=False) + "\n"
        out = os.path.join(OUT, _standard_filename(name))
        if check:
            existing = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
            if existing != text:
                print(f"FAIL [GEN-001] {name}: generated spec is stale — regenerate (registry/generated/)")
                drift.append(name)
            else:
                print(f"ok (fresh)  {name} → {os.path.relpath(out, ROOT)} ({len(spec['spec']['properties'])} props)")
        else:
            open(out, "w", encoding="utf-8").write(text)
            print(f"wrote  {name} → {os.path.relpath(out, ROOT)} ({len(spec['spec']['properties'])} props)")
    drift += group_views(by_name, has_children, check)
    # GEN-003: a served spec that no class produces is an orphan (a renamed class left its old file
    # behind, and the estate read it as a served version at the old spec). Refused, never silently kept.
    produced = {_standard_filename(name) for name in types}
    for f in sorted(os.listdir(OUT)):
        if f.endswith(".json") and f not in produced:
            if check:
                print(f"FAIL [GEN-003] registry/generated/{f}: no class produces this spec — delete it")
                drift.append(f)
            else:
                # A normal regenerate DELETES any top-level .json here that no class produces. This
                # directory holds served class specs and nothing else; another tool's output parked
                # here goes with the next regenerate (registry/generated/README.md).
                os.remove(os.path.join(OUT, f))
                print(f"removed registry/generated/{f} (no class produces it)")
    print(f"{n} class(es) compiled (types + orderable bases), {len(drift)} issue(s)")
    return 1 if drift else 0


def group_views(by_name, has_children, check):
    """One view per usage-group term (ADR-082): the classes filed under it, with where each lives.
    Git has no hard links, so a class sits in ONE directory and every other filing is this view.
    Written to registry/generated/groups/<term>.json; `--check` reports a stale or orphaned view."""
    tax = yaml.safe_load(open(os.path.join(ROOT, "taxonomies", "usage-group.yaml"), encoding="utf-8"))
    terms = [t["term"] for t in tax["terms"] if t.get("parent")]
    views = {t: [] for t in terms}
    for name, cls in sorted(by_name.items()):
        if cls.get("class") != "base":
            continue
        for term in cls.get("filed_under") or []:
            if term in views:
                views[term].append({"class": name, "version": cls["version"],
                                    "instantiable": cls.get("instantiable") is not False,
                                    "path": _class_path(cls, has_children.get(name, False)),
                                    "types": sorted(n for n, c in by_name.items() if c.get("parent") == name)})
    gdir = os.path.join(OUT, "groups")
    os.makedirs(gdir, exist_ok=True)
    issues = []
    for term in terms:
        text = json.dumps({"usage_group": term, "generated": True, "classes": views[term]},
                          indent=2, ensure_ascii=False) + "\n"
        out = os.path.join(gdir, term + ".json")
        if check:
            existing = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
            if existing != text:
                print(f"FAIL [GEN-001] usage-group view {term}: stale — regenerate (registry/generated/groups/)")
                issues.append(term)
        else:
            open(out, "w", encoding="utf-8").write(text)
    for stray in sorted(os.listdir(gdir)):
        if stray.endswith(".json") and stray[:-5] not in terms:
            print(f"FAIL [GEN-001] usage-group view {stray}: names no term in the usage-group taxonomy")
            issues.append(stray)
    print(f"{len(terms)} usage-group view(s) {'checked' if check else 'written'} (registry/generated/groups/)")
    return issues


def _class_path(cls, has_children):
    """Where the class file sits (CLS-PATH-001 keeps the path honest; the view only reports it)."""
    return _PATHS.get(cls["resource_type"])


if __name__ == "__main__":
    sys.exit(main())
