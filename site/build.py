#!/usr/bin/env python3
"""Build udlm.dev: every published UDLM document at its `$id`, plus a landing page.

The site is the registry, served. Each file is written at the path its `$id` names on udlm.dev, so
`https://udlm.dev/registry/udlm/1.0/Machine.VM/2.6.0.json` is the served spec in
registry/generated/, byte for byte in meaning. Nothing is hand-copied, so the site cannot drift from
the repository (row 190: every served URL ends in its extension, so a static host serves it as JSON).

What is published:
  - the record schemas and meta-schemas, registry/*.schema.json
  - the facets, registry/facets/*.json
  - the served class specs, registry/generated/*.json
  - the class definitions, registry/classes/**/*.yaml, as JSON

**Go-forward, append-only.** The site starts at row 190, the commit that added
`registry/tools/served_url.py`. Class specs and class definitions carry their version in the URL, so
every version that existed on any commit since then stays published: the build reads them from git
history as well as from the tree, and a version is never removed. Two commits may not publish one
versioned URL with different identity bytes (the publish law, ADR-051); the build refuses that.

**What upstream published stays published, in upstream's bytes.** A class or served spec marked
`unreleased: true` names its last published version, and its content is not that version (row 205), so
its own bytes are never served. Upstream's published set is every class version upstream's pin
manifest records (`--published-ref`, default dcm-project/udlm main, fetched when missing). For each of
those versions the site serves the bytes upstream published, read from upstream's history: a served
spec byte for byte, a class definition as JSON with the digest upstream's manifest records. They fill
any URL the fork does not serve; a copy the fork serves under row 190's re-baseline stays as it is.
An `unreleased` number upstream never published is not served at all.
Record schemas and facets are versioned by the spec segment and edited
in place while the spec is 1.0 pre-release, so they are served from the tree as they are now.

A class definition is the authored class record, not a JSON Schema: its `$ref`s are relative to the
repository's layout and are kept exactly, so the served JSON has the same RFC 8785 digest as the
pin manifest records. A consumer validates a record against the served spec its `type_ref` names.

Usage:  python3 site/build.py --out <dir> [--published-ref <git ref>]
Exit 1 if two documents claim one URL with different identity bytes, a `$id` in the tree is not
a served udlm.dev URL, or upstream's published set cannot be read. Needs the full git history (CI: fetch-depth 0).
"""
import argparse
import glob
import subprocess
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "registry", "tools"))
import generate_pin_manifest as _pin  # noqa: E402  one YAML loader for the digest and the site
HOST = "https://udlm.dev/"
UPSTREAM_URL = "https://github.com/dcm-project/udlm.git"


VERSIONED = ("registry/generated/", "registry/classes/")


def _git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, check=True).stdout


def launch_commit():
    """The commit that added the served-URL form (row 190): the site's first content."""
    added = _git("log", "--diff-filter=A", "--format=%H", "--", "registry/tools/served_url.py").split()
    if not added:
        sys.exit("site: no commit adds registry/tools/served_url.py; is the history shallow? (fetch-depth: 0)")
    return added[-1]


def _versioned_docs(path, text):
    if path.startswith("registry/generated/") and path.endswith(".json") and "/groups/" not in path:
        return [json.loads(text)]
    if path.startswith(("registry/classes/", "registry/examples/classes/")) and path.endswith(".yaml"):
        return [d for d in _pin.parse_documents(text, path) if d.get("record_type") == "class"]
    return []


def history_sources():
    """(label, document) for every versioned document on any commit since the launch, oldest first.
    Blobs are read once each; a document from before row 190 has no served URL and is skipped."""
    launch = launch_commit()
    seen, out = set(), []
    log = _git("log", "--reverse", "--no-merges", "--format=commit %H", "--raw", "--no-abbrev",
               f"{launch}^..HEAD", "--", *VERSIONED)
    commit = None
    for line in log.splitlines():
        if line.startswith("commit "):
            commit = line.split()[1][:12]
        elif line.startswith(":"):
            meta, path = line.split("\t", 1)
            blob, status = meta.split()[3], meta.split()[4]
            if status.startswith("D") or blob in seen:
                continue
            seen.add(blob)
            for doc in _versioned_docs(path, _git("cat-file", "blob", blob)):
                if str(doc.get("$id", "")).endswith(".json"):
                    out.append((f"{path}@{commit}", doc))
    return out


def published_sources(ref="up/main"):
    """(label, document, bytes) for every class version upstream's pin manifest records, in upstream's bytes.

    A served spec is the blob upstream committed, byte for byte. A class definition is the YAML blob whose
    digest the manifest records, served as JSON like every class definition. Raises SystemExit when the set
    cannot be read: building without it would drop every version only upstream holds."""
    if subprocess.run(["git", "-C", ROOT, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
                      capture_output=True).returncode != 0 and ref == "up/main":
        subprocess.run(["git", "-C", ROOT, "fetch", "--quiet", UPSTREAM_URL, "main:refs/remotes/up/main"],
                       capture_output=True)
    try:
        manifest = json.loads(_git("show", f"{ref}:registry/pin-manifest.json"))
    except subprocess.CalledProcessError:
        sys.exit(f"site: cannot read upstream's published set at {ref!r}; refusing to build without it")
    want = {(key.split(":", 1)[1], v): d for key, e in manifest.items() if key.startswith("type:")
            for v, d in (e.get("versions") or {}).items()}
    classes, specs = {}, {}
    # Upstream's manifest also pins the worked example class (registry/examples/classes/), so its history is read too.
    log = _git("log", "--reverse", "--no-merges", "--format=commit %H", "--raw", "--no-abbrev", ref, "--", *VERSIONED,
               "registry/examples/classes/")
    commit, seen = None, set()
    for line in log.splitlines():
        if line.startswith("commit "):
            commit = line.split()[1][:12]
            continue
        if not line.startswith(":"):
            continue
        meta, path = line.split("\t", 1)
        blob, status = meta.split()[3], meta.split()[4]
        if status.startswith("D") or blob in seen:
            continue
        seen.add(blob)
        raw = subprocess.run(["git", "-C", ROOT, "cat-file", "blob", blob], capture_output=True, check=True).stdout
        try:
            docs = _versioned_docs(path, raw.decode("utf-8"))
        except Exception:
            continue                                    # an old blob this loader cannot read was never published
        for doc in docs:
            key = (doc.get("resource_type"), str(doc.get("version")))
            if key not in want or not isinstance(doc.get("$id"), str):
                continue
            if path.startswith(("registry/classes/", "registry/examples/classes/")):
                if _pin.digest(doc) == want[key]:
                    classes[key] = (f"upstream:{path}@{commit}", doc, json_bytes(doc))
            else:
                specs[key] = (f"upstream:{path}@{commit}", doc, raw)      # the newest bytes of that version
    return list(specs.values()) + list(classes.values())


def tree_sources():
    """(repo path, parsed document) for every document in the tree the site publishes."""
    reg = os.path.join(ROOT, "registry")
    for p in sorted(glob.glob(os.path.join(reg, "*.schema.json")) + glob.glob(os.path.join(reg, "facets", "*.json"))
                    + glob.glob(os.path.join(reg, "generated", "*.json"))):
        yield os.path.relpath(p, ROOT), json.load(open(p, encoding="utf-8"))
    for p in sorted(glob.glob(os.path.join(reg, "classes", "**", "*.yaml"), recursive=True)):
        for doc in _pin.parse_documents(open(p, encoding="utf-8").read(), p):
            if doc.get("record_type") == "class":
                yield os.path.relpath(p, ROOT), doc


def sources():
    """History first, the tree last, so the newest bytes of a version are the ones served."""
    yield from history_sources()
    yield from tree_sources()


def json_bytes(doc):
    # The pin manifest's loader keeps dates as strings, so a YAML class and its JSON serve one meaning:
    # the served file has the digest the manifest records.
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def build(out, entries=None, upstream=None):
    """Write the site to `out` from (label, document) pairs; a label with `@` came from history.
    `upstream` is (label, document, bytes) for each version upstream published (published_sources)."""
    published, docs, raw, fails = {}, {}, {}, []
    for rel, doc in (sources() if entries is None else entries):
        sid = doc.get("$id")
        if not isinstance(sid, str):
            continue                                   # not a published document (no $id)
        if doc.get("unreleased"):
            continue        # row 205: its own bytes are never served; upstream's bytes fill the URL below
        if not sid.startswith(HOST):
            fails.append(f"{rel}: $id {sid!r} is not on {HOST}")
            continue
        url_path = sid[len(HOST):]
        if not url_path.endswith(".json"):
            fails.append(f"{rel}: $id {sid!r} has no .json extension (row 190)")
            continue
        prior = published.get(url_path)
        if prior:
            if "@" not in prior["source"]:            # two files in the tree claim one URL
                fails.append(f"{rel}: $id {sid!r} is also claimed by {prior['source']}")
                continue
            if prior["digest"] != _pin.digest(doc):  # one version, two meanings
                fails.append(f"{rel}: {sid} was already published by {prior['source']} with different "
                             f"identity bytes; a published version never changes (ADR-051)")
                continue
        docs[url_path] = doc                      # newest bytes of one identity win (docs-only fields)
        published[url_path] = {"source": rel, "digest": _pin.digest(doc),
                               "version": doc.get("version", ""), "kind": kind_of(rel, doc)}
    for label, doc, body in (upstream or []):
        sid = doc["$id"]
        url_path = sid[len(HOST):] if sid.startswith(HOST) else None
        if url_path is None:
            fails.append(f"{label}: $id {sid!r} is not on {HOST}")
            continue
        url_path += "" if url_path.endswith(".json") else ".json"     # served where row 190 puts it
        if url_path in published:
            continue                                   # the fork serves it already (row 190's re-baseline)
        raw[url_path] = body
        published[url_path] = {"source": label, "digest": _pin.digest(doc),
                               "version": doc.get("version", ""), "kind": kind_of(label.split(":", 1)[1], doc)}
    for url_path in set(docs) | set(raw):
        target = os.path.join(out, url_path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(raw[url_path] if url_path in raw else json_bytes(docs[url_path]))
    for name, body in (("index.html", landing(published)), ("404.html", not_found()),
                       ("CNAME", "udlm.dev\n"), (".nojekyll", "")):
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            fh.write(body)
    with open(os.path.join(out, "registry", "index.json"), "w", encoding="utf-8") as fh:
        json.dump({p: {k: v for k, v in m.items() if k not in ("source", "digest")} | {"url": HOST + p}
                   for p, m in sorted(published.items())}, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return published, fails


def kind_of(rel, doc):
    if rel.startswith("registry/generated/"):
        return "served class spec"
    if rel.startswith(("registry/classes/", "registry/examples/classes/")):
        return "class definition"
    if rel.startswith("registry/facets/"):
        return "facet"
    return "schema"


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1b1b1b}}
h1{{margin-bottom:.2rem}} .lede{{color:#444;margin-top:0}} table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{text-align:left;padding:.25rem .5rem;border-bottom:1px solid #e4e4e4}} code,a{{word-break:break-all}}
@media (prefers-color-scheme: dark){{body{{background:#121212;color:#e8e8e8}} .lede{{color:#b5b5b5}} th,td{{border-color:#333}} a{{color:#8ab4f8}}}}
</style></head><body>
{body}
</body></html>
"""


def landing(published):
    groups = {}
    for p, m in sorted(published.items()):
        groups.setdefault(m["kind"], []).append((p, m))
    sections = []
    for kind in ("served class spec", "class definition", "schema", "facet"):
        rows = "".join(f"<tr><td><a href=\"/{html.escape(p)}\"><code>{html.escape(p)}</code></a></td>"
                       f"<td>{html.escape(str(m['version']))}</td></tr>" for p, m in groups.get(kind, []))
        sections.append(f"<h2>{html.escape(kind.capitalize())}s ({len(groups.get(kind, []))})</h2>"
                        f"<table><tr><th>URL</th><th>Version</th></tr>{rows}</table>")
    body = (
        "<h1>UDLM</h1>"
        "<p class=\"lede\">The Universal Data Lifecycle Model: the data model under the DCM project.</p>"
        "<p>This site serves every published UDLM document at its <code>$id</code>. A record's "
        "<code>type_ref</code> names the served class spec it was written against, and that URL "
        "returns the JSON Schema to validate it with. Once a version is published here it is never "
        "removed.</p>"
        "<p>Source, specification and decisions: "
        "<a href=\"https://github.com/dcm-project/udlm\">github.com/dcm-project/udlm</a>. "
        "Machine-readable index: <a href=\"/registry/index.json\"><code>/registry/index.json</code></a>.</p>"
        + "".join(sections))
    return PAGE.format(title="UDLM: the Universal Data Lifecycle Model", body=body)


def not_found():
    body = ("<h1>Not found</h1><p>Nothing is published at this address. Every UDLM document is listed on "
            "the <a href=\"/\">home page</a> and in <a href=\"/registry/index.json\">/registry/index.json</a>.</p>")
    return PAGE.format(title="Not found: UDLM", body=body)


def self_test():
    """The publishing rules, on documents in memory."""
    import tempfile
    sid = "https://udlm.dev/registry/udlm/1.0/Probe/{}.json"
    v1 = {"$id": sid.format("1.0.0"), "version": "1.0.0", "resource_type": "Probe", "a": 1}
    v2 = {"$id": sid.format("1.1.0"), "version": "1.1.0", "resource_type": "Probe", "a": 2}
    vm = {"$id": "https://udlm.dev/registry/udlm/1.0/Machine.VM/2.6.0", "version": "2.6.0",
          "resource_type": "Machine.VM", "a": 1}
    vm_bytes = json.dumps(vm, indent=2).encode()
    cases = [
        ("a version from history stays published after the tree moves on",
         [("registry/generated/probe.json@c1", v1), ("registry/generated/probe.json", v2)], 2, 0),
        ("one version with two meanings is refused",
         [("registry/generated/probe.json@c1", v1), ("registry/generated/probe.json", dict(v1, a=9))], 1, 1),
        ("a docs-only change to a version serves the newest bytes",
         [("registry/generated/probe.json@c1", v1), ("registry/generated/probe.json", dict(v1, coverage=["x"]))], 1, 0),
        ("two files in the tree claiming one URL are refused",
         [("registry/a.schema.json", v1), ("registry/b.schema.json", v1)], 1, 1),
        ("a version never published is not served",
         [("registry/generated/probe.json", dict(v2, a=9, unreleased=True))], 0, 0),
        ("an unreleased copy of a version the fork published keeps the published bytes",
         [("registry/generated/probe.json@c1", v1), ("registry/generated/probe.json", dict(v1, a=9, unreleased=True))],
         1, 0),
        ("a URL without its extension is refused",
         [("registry/generated/probe.json", dict(v1, **{"$id": sid.format("1.0.0")[:-5]}))], 0, 1),
    ]
    bad = 0
    for name, entries, n_pub, n_fail in cases:
        with tempfile.TemporaryDirectory() as out:
            os.makedirs(os.path.join(out, "registry"))
            published, fails = build(out, entries)
        ok = len(published) == n_pub and len(fails) == n_fail
        bad += not ok
        print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else f" — {len(published)} published, {fails}"))
    # Upstream published Machine.VM 2.6.0; the fork's copy is marked. The site serves upstream's bytes, not the copy.
    with tempfile.TemporaryDirectory() as out:
        os.makedirs(os.path.join(out, "registry"))
        build(out, [("registry/generated/machine.vm.json",
                     dict(vm, **{"$id": vm["$id"] + ".json"}, a=9, unreleased=True))],
              [("upstream:registry/generated/machine.vm.json@u1", vm, vm_bytes)])
        served = open(os.path.join(out, "registry/udlm/1.0/Machine.VM/2.6.0.json"), "rb").read()
    ok = served == vm_bytes
    bad += not ok
    print(("  ok   " if ok else "  FAIL ") + "a version upstream published is served in upstream's bytes, never the marked copy")
    # The same on real data: Machine.VM 2.6.0 as upstream's main holds it.
    try:
        # published_sources() fetches up/main when it is missing (a CI checkout has only origin), so it runs first.
        sources = published_sources()
        want = subprocess.run(["git", "-C", ROOT, "show", "up/main:registry/generated/machine.vm.json"],
                              capture_output=True, check=True).stdout
        entry = next(e for e in sources if e[1].get("resource_type") == "Machine.VM"
                     and str(e[1].get("version")) == "2.6.0" and e[0].startswith("upstream:registry/generated/"))
        ok = entry[2] == want and json.loads(want)["version"] == "2.6.0"
    except (subprocess.CalledProcessError, StopIteration, SystemExit) as e:
        ok, want = False, e
    bad += not ok
    print(("  ok   " if ok else "  FAIL ") + "Machine.VM 2.6.0 is served in the bytes upstream's main holds"
          + ("" if ok else f" — {want!r}"[:200]))
    with tempfile.TemporaryDirectory() as out:
        os.makedirs(os.path.join(out, "registry"))
        build(out, [("registry/generated/probe.json", dict(v1, coverage=["x"]))])
        served = json.load(open(os.path.join(out, "registry/udlm/1.0/Probe/1.0.0.json")))
    ok = served.get("coverage") == ["x"]
    bad += not ok
    print(("  ok   " if ok else "  FAIL ") + "the served file is the newest bytes")
    print(f"site self-test: {bad} failure(s)")
    return 1 if bad else 0


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--out")
    a.add_argument("--self-test", action="store_true")
    a.add_argument("--published-ref", default="up/main",
                   help="the git ref whose pin manifest and history are upstream's published set")
    args = a.parse_args()
    if args.self_test:
        return self_test()
    if not args.out:
        a.error("--out is required")
    os.makedirs(args.out, exist_ok=True)
    published, fails = build(args.out, upstream=published_sources(args.published_ref))
    for f in fails:
        print("FAIL", f)
    from_upstream = sum(1 for m in published.values() if m["source"].startswith("upstream:"))
    print(f"site: {len(published)} document(s) published at their $id ({from_upstream} in upstream's bytes); "
          f"{len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
