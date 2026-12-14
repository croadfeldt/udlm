#!/usr/bin/env python3
"""The one place the form of a served UDLM URL is written down (row 190).

Every document UDLM publishes is served at its `$id` on udlm.dev, and every served URL ends in the
file's extension, so a static host serves it with the right content type and nothing has to be set
on the server:

  served class spec   https://udlm.dev/registry/udlm/<spec>/<Class>/<version>.json
  class definition    https://udlm.dev/registry/udlm/<spec>/class/<Class>/<version>.json
  record schema       https://udlm.dev/registry/udlm/<spec>/<name>.schema.json
  facet               https://udlm.dev/registry/udlm/<spec>/facets/<name>.facet.json

`<spec>` is the MAJOR.MINOR of `conforms_to` (`udlm/1.0` -> `1.0`). A record's `type_ref` is one of
the first two (row 105 says which). Tools build these URLs with the functions here and read them
with `parse`, so the form is written once.

`before_row_190` undoes the row-190 rewrite on a document. The identity gate and the pin manifest
use it to recognize a document whose only change is that rewrite, so the one-time re-baseline is
proven, not asserted: the old digest must be reproducible from the new bytes.
"""
import re

HOST = "https://udlm.dev"
REGISTRY = f"{HOST}/registry/udlm"
EXTENSION = ".json"

_CLASS_URL = re.compile(
    r"^https://udlm\.dev/registry/udlm/(?P<spec>[0-9]+\.[0-9]+)/(?P<definition>class/)?"
    r"(?P<cls>[A-Za-z][A-Za-z0-9.]*)/(?P<version>[0-9]+\.[0-9]+\.[0-9]+)\.json$")

# Row 190's two rewrites, in reverse.
_SUFFIXED = re.compile(
    r"(https://udlm\.dev/registry/udlm/[0-9]+\.[0-9]+/(?:class/)?[A-Za-z][A-Za-z0-9.]*/"
    r"[0-9]+\.[0-9]+\.[0-9]+)\.json")
# The meta-schemas that had no spec segment before row 190.
RELOCATED_META_SCHEMAS = ("class", "composition", "composition-record", "resource-type-spec",
                          "rule-id-registry", "walk-registry")
_RELOCATED = re.compile(
    r"https://udlm\.dev/registry/udlm/1\.0/(" + "|".join(map(re.escape, RELOCATED_META_SCHEMAS))
    + r")\.schema\.json")


def spec_segment(conforms_to):
    """`udlm/1.0` -> `1.0`."""
    return conforms_to.split("/", 1)[1]


def served_spec(spec, cls, version):
    return f"{REGISTRY}/{spec}/{cls}/{version}{EXTENSION}"


def class_definition(spec, cls, version):
    return f"{REGISTRY}/{spec}/class/{cls}/{version}{EXTENSION}"


def parse(url):
    """A class URL's parts: {spec, cls, version, definition}, or None if it is not one."""
    m = _CLASS_URL.match(url) if isinstance(url, str) else None
    if not m:
        return None
    return {"spec": m["spec"], "cls": m["cls"], "version": m["version"],
            "definition": bool(m["definition"])}


def before_row_190(value):
    """The value as it was before row 190: suffixes removed, meta-schemas back at the old path."""
    if isinstance(value, str):
        return _RELOCATED.sub(r"https://udlm.dev/registry/\1.schema.json", _SUFFIXED.sub(r"\1", value))
    if isinstance(value, list):
        return [before_row_190(v) for v in value]
    if isinstance(value, dict):
        return {before_row_190(k): before_row_190(v) for k, v in value.items()}
    return value


def self_test():
    spec_url = served_spec("1.0", "Machine.VM", "2.9.0")
    assert spec_url == "https://udlm.dev/registry/udlm/1.0/Machine.VM/2.9.0.json"
    assert parse(spec_url) == {"spec": "1.0", "cls": "Machine.VM", "version": "2.9.0", "definition": False}
    defn = class_definition("1.0", "Machine.VM.X", "1.0.0")
    assert parse(defn)["definition"] is True
    assert parse("https://udlm.dev/registry/udlm/1.0/Machine.VM/2.9.0") is None, "no suffix is not served"
    assert before_row_190({"$id": spec_url, "n": [defn]}) == {
        "$id": "https://udlm.dev/registry/udlm/1.0/Machine.VM/2.9.0",
        "n": ["https://udlm.dev/registry/udlm/1.0/class/Machine.VM.X/1.0.0"]}
    assert before_row_190("https://udlm.dev/registry/udlm/1.0/class.schema.json") == \
        "https://udlm.dev/registry/class.schema.json"
    assert before_row_190("https://udlm.dev/registry/udlm/1.0/policy.schema.json") == \
        "https://udlm.dev/registry/udlm/1.0/policy.schema.json", "a schema that always had its segment stays"
    print("served_url self-test: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(self_test())
