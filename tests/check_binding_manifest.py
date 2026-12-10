#!/usr/bin/env python3
"""REG-014 fails closed. `registry/tools/validate.py` checks a provider binding's version against the
pin manifest. If the manifest is missing, unreadable or lists no class, every binding must be refused:
read as empty, the manifest would let any version through.

Usage: check_binding_manifest.py        (runs the cases; exit 1 on any failure)
"""
import importlib.util
import json
import os
import pathlib
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load():
    spec = importlib.util.spec_from_file_location("_val_manifest", os.path.join(ROOT, "registry/tools/validate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def errors_with(mod, manifest_path, doc):
    mod.PIN_MANIFEST, mod._PUBLISHED, mod._PUBLISHED_ERROR = pathlib.Path(manifest_path), None, None
    return mod.check_class_bindings(doc)


def main():
    mod = load()
    real = mod.PIN_MANIFEST
    fqn, versions = next((k[len("type:"):], v["versions"]) for k, v in json.load(open(real)).items()
                         if k.startswith("type:") and v.get("versions"))
    good = {"capability_profiles": {"realize_resources": {"resource_types": [
        {"fqn": fqn, "version": sorted(versions)[0]}]}}}
    never = {"capability_profiles": {"realize_resources": {"resource_types": [
        {"fqn": fqn, "version": "999.0.0"}]}}}
    none = {"capability_profiles": {"realize_resources": {"resource_types": []}}}
    tmp = tempfile.mkdtemp()
    garbled, empty = os.path.join(tmp, "garbled.json"), os.path.join(tmp, "empty.json")
    open(garbled, "w").write("{not json")
    open(empty, "w").write("{}")
    missing = os.path.join(tmp, "absent.json")
    cases = [
        ("the real manifest accepts a published version", real, good, False),
        ("the real manifest refuses a version never published", real, never, True),
        ("a missing manifest refuses a published version", missing, good, True),
        ("an unreadable manifest refuses a published version", garbled, good, True),
        ("a manifest that lists no class refuses a published version", empty, good, True),
        ("a missing manifest says nothing about a registration with no binding", missing, none, False),
    ]
    bad = 0
    for name, path, doc, want_refused in cases:
        errs = errors_with(mod, path, doc)
        if bool(errs) != want_refused or any("REG-014" not in e for e in errs):
            bad += 1
            print(f"FAIL {name}: got {errs}")
    print(f"check_binding_manifest: {len(cases)} case(s), {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
