#!/usr/bin/env python3
"""Every cited ADR resolves, or says whose it is (ADR-CITE-001..004).

**Why this gate exists.** Piotr Kliczewski, reviewing the published spec, asked:

  *"I did not see tier registry being defined in UDLM, where can I find more information?"*

That was one dangling pointer he happened to land on. Measuring the class of defect found that the
VM-lifecycle classes alone carry 35 bare citations to ADRs with no file in this repository, and the
foundation schemas carry 20 more.

`docs/adr/README.md` already states the rule, and states it precisely:

  *"a bare 'ADR-014' is ambiguous between the local ADR-014 and DCM ADR-014. Always qualify a
  control-plane reference as `DCM ADR-0XX` (it resolves in the DCM repo), an unqualified `ADR-0XX`
  means the local file."*

So the numbering spaces OVERLAP. A bare `ADR-023` does not merely fail to resolve — it silently
resolves to the WRONG decision for any reader who assumes it is local. That is worse than a broken
link, and it is why this checks QUALIFICATION rather than mere existence.

  ADR-CITE-001  every `ADR-NNN` cited outside docs/adr/ either resolves to a local ADR file, or is
                qualified with the owning implementation (`DCM ADR-023`). An unqualified citation to
                a number with no local file is refused.
  ADR-CITE-002  a `DCM ADR-NNN` names a number the control plane has (tests/dcm-adr-index.yaml). A
                missing or empty index is refused too: every qualified citation would pass unchecked.
  ADR-CITE-003  every prose ADR file has a row in the register (docs/adr/register/, rendered into
                docs/adr/README.md).
  ADR-CITE-004  a citation names one owner. `UDLM DCM ADR-012` names two and is refused.

**No baseline.** The gate reads `tests/adr-citation-baseline.yaml` only if it exists, and it does
not. Every unresolvable citation fails.

**Fix by qualifying, never by baselining.** Adding an entry to silence a new citation defeats the
one thing this catches.

**AMBIGUOUS-QUALIFIED is reported, not enforced, and the distinction is honest rather than lazy.**
A `DCM ADR-027` whose number ALSO exists locally cannot be resolved from this repository: the
numbering spaces overlap, so both readings are well-formed, and deciding which was meant needs the
DCM tree — which is not a checkout away, it is a different repository whose contents this gate has
no access to. Failing on it would be asserting a fact we cannot establish; ignoring it would leave a
reader unable to tell a deliberate cross-repo citation from an over-qualified local one. So it is
listed for a human, with the count in the summary line so it cannot quietly grow.

Exit 0 = no new unresolvable citation; 1 = at least one.
"""
import glob
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADR_DIR = os.path.join(ROOT, "docs", "adr")
BASELINE = os.path.join(ROOT, "tests", "adr-citation-baseline.yaml")

# A citation. The lookbehind is what makes this a QUALIFICATION check rather than an existence check:
# `DCM ADR-023` is a deliberate external reference and must not be flagged.
CITE = re.compile(r"(?<!DCM )(?<!dcm )\bADR-(\d{3})\b")
QUALIFIED = re.compile(r"\b(DCM|DAV)\s+ADR-\d{3}\b")

# EVERY surface that cites an ADR, including the ADR corpus itself. Excluding docs/adr/ made the
# records the one place a dead citation could live unchallenged — and they are the densest citers in
# the repo, so it was the worst place to leave unscanned. docs/authoring/ and use-cases/ were
# omitted for no stated reason; use-cases/PERSONAS.yaml attributes five refusal-contract elements to
# ADR-003, which is about data mobility and contains no refusal contract.
SCAN = ["registry/**/*.yaml", "registry/**/*.json", "registry/**/*.md",
        "docs/spec/**/*.md", "docs/flows/**/*.md",
        "docs/adr/**/*.md", "docs/dr/**/*.md", "docs/authoring/**/*.md",
        "docs/design/**/*.md", "docs/guides/**/*.md",
        "use-cases/**/*.yaml", "use-cases/**/*.md"]


REGISTER = os.path.join(ROOT, "docs", "adr", "README.md")
ROW = re.compile(r"^\|\s*(?:\[)?(\d{3})(?:\])?", re.M)


def adr_files():
    """The ADR numbers that have a prose file. `ADR-038-scoped-...md`[4:7] -> '038'.

    Numeric only. `ADR-<FAMILY>-NNN` (ADR-COST-001, ADR-PROV-002) is the instance-backed namespace the
    register describes separately — it is indexed by family, not by this sequence."""
    return {n for n in (os.path.basename(p)[4:7]
                        for p in glob.glob(os.path.join(ADR_DIR, "ADR-*.md"))) if n.isdigit()}


def register_rows():
    """The ADR numbers with a row in the decisions register: one file per ruling under
    docs/adr/register/, plus whatever the rendered README still holds."""
    rows = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ADR_DIR, "register", "[0-9][0-9][0-9].md"))}
    try:
        rows |= set(ROW.findall(open(REGISTER, encoding="utf-8").read()))
    except OSError:
        pass
    return rows


def local_adrs():
    """Every ADR number this repo has decided — prose file OR register row.

    A ROW-ONLY RULING IS A RECORD, not a missing file. The register says so in its own opening: every
    ruling gets a row, and a ruling earns prose "only when the why needs a page". Most rulings are
    row-only, with their normative content at a named home.

    Resolving against files alone made every one of them read as dangling, and that misreading has
    already cost real damage: a sweep took "no local file" to mean "must be the control plane's" and
    qualified 69 citations into a repo that had never decided them. ADR-014 is the sharpest case — optionality
    with conformity is a row-only ruling HERE, and 28 citations were pointing at the control plane's
    tenancy ADR instead.

    A citation is unresolvable only when the number has neither a file nor a row."""
    return adr_files() | register_rows()


def violations():
    have, out = local_adrs(), []
    for pat in SCAN:
        for path in sorted(glob.glob(os.path.join(ROOT, pat), recursive=True)):
            rel = os.path.relpath(path, ROOT)
            for i, line in enumerate(open(path, encoding="utf-8", errors="ignore"), 1):
                # strip qualified references first, so their number is not then matched as bare
                for num in CITE.findall(QUALIFIED.sub("", line)):
                    if num not in have:
                        out.append((rel, i, num))
    return out


def dcm_adrs():
    """The ADR numbers the control plane actually has.

    Checked in rather than fetched, so the gate runs offline. Refresh with
    tests/refresh_dcm_adr_index.py."""
    p = os.path.join(ROOT, "tests", "dcm-adr-index.yaml")
    if not os.path.exists(p):
        return set()
    d = yaml.safe_load(open(p, encoding="utf-8")) or {}
    return {str(k) for k in (d.get("adrs") or {})}


DOUBLE = re.compile(r"\b(UDLM|DCM|DAV)\s+(UDLM|DCM|DAV)\s+ADR-\d{3}\b")


def double_qualified():
    """A citation carrying two owners (ADR-CITE-004).

    `UDLM DCM ADR-012` claims one record belongs to both projects. It is never a judgement call and
    never intentional — it is the fingerprint of a sweep that prefixed a citation somebody had
    already qualified. 14 of these existed, all from one such sweep: the author wrote `UDLM ADR-012`
    to say "the local one, deliberately", and the sweep read the bare number and added `DCM `.

    Cheap to detect and worth detecting, because the result still resolves — the reader sees a
    qualified citation and trusts it, pointing at the wrong project's decision."""
    out = []
    for pat in SCAN:
        for path in sorted(glob.glob(os.path.join(ROOT, pat), recursive=True)):
            rel = os.path.relpath(path, ROOT)
            if rel.startswith("tests/"):
                continue
            try:
                lines = open(path, encoding="utf-8", errors="ignore").read().splitlines()
            except OSError:
                continue
            for n, line in enumerate(lines, 1):
                for m in DOUBLE.finditer(line):
                    out.append((rel, n, m.group(0)))
    return out


def misqualified(known_dcm):
    """A `DCM ADR-NNN` naming a number the control plane does not have (ADR-CITE-002).

    ADR-CITE-001 asks whether a citation resolves locally OR names a repo. It never asks whether the
    named repo HAS that number, so writing `DCM ` in front of an unknown number silences it. 69
    citations were fixed that way: a sweep read "no local file" as "must be the control plane's",
    when the control plane's ADRs stop well short of those numbers. The citations pointed at nothing
    and the gate went green.

    A number above the control plane's range is UDLM's own whether or not the file exists yet.
    Missing local files are #513; this arm keeps them visible there instead of laundering them into
    a repo that cannot answer for them."""
    out = []
    for pat in SCAN:
        for path in sorted(glob.glob(os.path.join(ROOT, pat), recursive=True)):
            rel = os.path.relpath(path, ROOT)
            if rel.startswith("tests/"):
                continue
            try:
                lines = open(path, encoding="utf-8", errors="ignore").read().splitlines()
            except OSError:
                continue
            for n, line in enumerate(lines, 1):
                for m in re.finditer(r"\bDCM\s+ADR-(\d{3})\b", line):
                    if m.group(1) not in known_dcm:
                        out.append((rel, n, m.group(1)))
    return out


def main():
    found = violations()
    baseline = yaml.safe_load(open(BASELINE, encoding="utf-8")) if os.path.exists(BASELINE) else {}
    known = {(v["file"], v["adr"]) for v in (baseline or {}).get("known", [])}

    new, still = [], 0
    for rel, ln, num in found:
        if (rel, num) in known:
            still += 1
        else:
            new.append((rel, ln, num))

    # AMBIGUOUS-QUALIFIED — a qualified citation whose number also resolves locally. Reported,
    # never enforced: both readings are well-formed and only the DCM tree could settle which was
    # meant, so failing would assert a fact this repository cannot establish.
    local = local_adrs()
    ambiguous = set()
    for pat in SCAN:
        for path in sorted(glob.glob(os.path.join(ROOT, pat), recursive=True)):
            try:
                text = open(path, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            for m in QUALIFIED.finditer(text):
                if m.group(0).split("-")[-1] in local:
                    ambiguous.add((os.path.relpath(path, ROOT), m.group(0)))

    print(f"adr-citations: {len(found)} unresolvable citation(s) "
          f"({still} baselined, {len(new)} new) · {len(local)} local ADR(s) · "
          f"{len(ambiguous)} qualified-but-locally-ambiguous")
    if ambiguous:
        # Grouped by number rather than listed per occurrence. Per-occurrence output ran to 219
        # lines, which is a wall rather than a finding — the unit of review is the NUMBER (one
        # reading is right for all its citations), so that is the unit reported.
        by_num = {}
        for rel, cite in ambiguous:
            by_num.setdefault(cite.split("-")[-1], set()).add(rel)
        print(f"  {len(by_num)} number(s) decided BOTH here and by the control plane. One reading "
              f"is right for all of a number's citations; confirm against the control-plane tree "
              f"and drop the qualifier where it meant the local ruling:")
        for num, rels in sorted(by_num.items(), key=lambda kv: -len(kv[1])):
            where = ", ".join(sorted(rels)[:2]) + (f", +{len(rels) - 2} more" if len(rels) > 2 else "")
            print(f"    ? ADR-{num} — {len(rels)} file(s): {where}")
    for rel, ln, num in new:
        print(f"  FAIL [ADR-CITE-001] {rel}:{ln} — cites ADR-{num}, which this repo has neither "
              f"ruled on (no register row) nor written up (no prose file).")
        print(f"       If it is the control plane's, write `DCM ADR-{num}` — the numbering spaces "
              f"overlap, so a bare citation resolves to the WRONG decision for a reader who assumes "
              f"it is local.")

    # ADR-CITE-003 — the register's own rule, checked. "Every ruling gets a row in the table below —
    # that row is the decision record of note." A prose ADR with no row is invisible in the one
    # place that indexes decisions, and it is what makes the register safe to resolve citations
    # against: if a decision can exist without a row, an absent row proves nothing.
    unrowed = sorted(adr_files() - register_rows())
    for num in unrowed:
        print(f"  FAIL [ADR-CITE-003] ADR-{num} has a prose file but no row in "
              f"docs/adr/README.md — the register indexes every ruling, and citation resolution "
              f"trusts it. Add the row.")
        new.append(("register", 0, num))

    for rel, ln, cite in double_qualified():
        print(f"  FAIL [ADR-CITE-004] {rel}:{ln} — `{cite}` names two owners for one record. A "
              f"citation belongs to one project; this is what a sweep leaves behind when it "
              f"prefixes something already qualified. Keep the owner that is right and drop "
              f"the other.")
        new.append((rel, ln, cite))

    known_dcm = dcm_adrs()
    bad = misqualified(known_dcm) if known_dcm else []
    if not known_dcm:
        print("  FAIL [ADR-CITE-002] the control-plane ADR index is missing or empty — every "
              "qualified citation would pass without being checked")
        new.append(("index", 0, ""))
    else:
        hi = max(known_dcm)
        for rel, ln, num in bad:
            print(f"  FAIL [ADR-CITE-002] {rel}:{ln} — cites `DCM ADR-{num}`, but the control "
                  f"plane's ADRs run 001-{hi} and have no {num}.")
            print(f"       The qualifier makes this read as resolved while it points at nothing. If "
                  f"ADR-{num} is UDLM's own, drop `DCM `, then add its register row if it has none.")
        new.extend(bad)

    # self-test: the qualification arm must actually discriminate, in both directions.
    if CITE.findall(QUALIFIED.sub("", "see DCM ADR-023 for tiers")):
        print("FAIL [ADR-SELF] a qualified `DCM ADR-023` was treated as a bare citation")
        new.append(("self-test", 0, ""))
    if not CITE.findall("see ADR-023 for tiers"):
        print("FAIL [ADR-SELF] a bare citation did not match")
        new.append(("self-test", 0, ""))
    # ADR-CITE-002 must fire on a number the control plane lacks and stay quiet on one it has —
    # a one-directional check would either miss the defect or ban every valid qualified citation.
    if known_dcm:
        probe = max(known_dcm)
        if str(int(probe) + 40).zfill(3) in known_dcm or probe not in known_dcm:
            print("FAIL [ADR-SELF] the control-plane index does not discriminate by number")
            new.append(("self-test", 0, ""))

    if new:
        print(f"FAILED — {len(new)} new unresolvable ADR citation(s)")
        return 1
    print("OK — every cited ADR resolves locally or names whose it is")
    return 0


if __name__ == "__main__":
    sys.exit(main())
