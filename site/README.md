# udlm.dev

This folder builds udlm.dev, the site that serves every published UDLM document at its `$id`. It settles how the site is built and the one rule it keeps: a version, once published, is never removed or changed.

## What it serves

- **Served class specs** from `registry/generated/`, at `/registry/udlm/<spec>/<Class>/<version>.json`. A record's `type_ref` names one of these, and a consumer validates the record against it.
- **Class definitions** from `registry/classes/`, at `/registry/udlm/<spec>/class/<Class>/<version>.json`, as JSON. A served definition has the digest the pin manifest records.
- **Record schemas and facets** from `registry/*.schema.json` and `registry/facets/`.
- **A landing page**, a 404 page, and a machine-readable index at https://udlm.dev/registry/index.json, which lists everything above.

Every URL ends in its extension (row 190), so GitHub Pages serves it as JSON with nothing in front of it.

## The publishing rule

The site starts at row 190, the commit that added `registry/tools/served_url.py`. Nothing from before it is served.

- **Versions are append-only.** The build reads every class spec and class definition from every commit since row 190, so a version stays served after the tree moves past it.
- **A version never changes meaning.** If two commits publish one versioned URL with different identity bytes, the build fails (ADR-051). A change to documentation-only fields, such as `coverage`, serves the newest bytes.
- **Record schemas are served as they are now.** They are versioned by the spec segment and edited in place while 1.0 is pre-release.

## Running it

```
python3 site/build.py --self-test      # the publishing rules, in memory
python3 site/build.py --out _site      # needs the full git history
python3 -m http.server --directory _site
```

The `site` workflow builds on every pull request and deploys on every push to main, from `dcm-project/udlm` only. Pages must use "GitHub Actions" as its source, with the custom domain `udlm.dev`.
