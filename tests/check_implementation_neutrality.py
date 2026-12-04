#!/usr/bin/env python3
"""The normative tier names no implementation (IMP-001): the gate Piotr Kliczewski's review asked for.

**Where this came from.** Six times across three review PRs on dcm-project/udlm, one reviewer made the
same structural objection and nothing in CI could see it:

  *"it is udlm we should not talk about any of the implementations (DCM)"*
  *"please do not refer to DCM. it is a data model and should not reason about the implementation"*
  *"this is DCM specific, let's remove it from here"*
  *"we should not talk about how dcm implements udlm here"*

The glossary already states the rule — *"UDLM is defined, validated, and used independently of any
implementation. Where DCM or DAV are named, they are examples, never requirements"* — and some
normative lines name one anyway. A rule nothing checks is indistinguishable from a rule nobody
wrote (DR-UDLM-002).

  IMP-001  a file in the normative tier — docs/spec/, docs/adr/, registry/ — does not name an
           implementation, unless the line marks it
           NON-NORMATIVE. The exemption is the point rather than a loophole: the glossary's own
           definition of DCM is a legitimate naming, and so is "DCM realizes this — non-normative
           example". What is not legitimate is a normative sentence whose subject is an
           implementation, because a conformant peer that is not that implementation cannot read it.

**Ratchet, not a wall.** Existing lines are listed in tests/implementation-neutrality-baseline.yaml
and report as WARN. A NEW reference fails CI. The alternative — failing on every existing line — would
mean either a sweep of every file before anything else lands, or the gate being disabled the first
time it blocked someone.

**Why line-level and not file-level.** A file that legitimately names DCM once in a background note
should not become blanket-exempt for the sentence somebody adds next month.

Exit 0 = no new implementation reference; 1 = at least one.
"""
import glob
import hashlib
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The normative tier is docs/spec/ AND docs/adr/. The ADRs were outside the scan when this gate
# landed, which was a 205-reference blind spot in exactly the tier the dcm-project review read most —
# ADR-038 alone carried 30. An ADR is where a decision is argued, so an unmarked implementation
# reference there does more damage than one in a schema description: it reads as the decision itself
# depending on one implementation.
SCAN_DIRS = [os.path.join(ROOT, "docs", "spec"), os.path.join(ROOT, "docs", "adr"),
             os.path.join(ROOT, "registry")]
# generated/ is a PROJECTION — a reference there is a copy of one in the authored class, and failing
# on both would make one defect look like two and be fixable in the wrong place.
SKIP = (os.sep + "generated" + os.sep,)
BASELINE = os.path.join(ROOT, "tests", "implementation-neutrality-baseline.yaml")

# The named implementations (GLOSSARY.md). DAV is included for the same reason DCM is: the case
# study rules that "UDLM does not depend on DAV", and a spec sentence about DAV breaks that.
IMPLS = re.compile(r"\b(DCM|DAV)\b")

# A line that MARKS itself non-normative is fine. This is the sanctioned form, and it is deliberately
# generous: the goal is that a reader can tell an example from a requirement, not that the word never
# appears. `croadfeldt/dcm` and similar repo pointers are addresses, not claims about behaviour.
EXEMPT = re.compile(
    r"non-normative|informative|for example|e\.g\.|illustrat|example implementation"
    r"|reference implementation|such as|croadfeldt/|dcm-project/|github\.com"
    r"|GLOSSARY|see \[|\]\(",
    re.I)

# A QUALIFIED POINTER is not prose about an implementation — it is a citation OF one, and the
# qualification is what makes it unambiguous. `DCM ADR-022` names a control-plane decision record;
# `DCM repo` names a repository. Both are the correct way to reference something that lives
# elsewhere, and the ADR-citation gate already requires exactly this form (ADR-CITE-001) — so
# flagging them here would have IMP-001 and ADR-CITE-001 pulling in opposite directions.
#
# Stripped BEFORE the implementation match, so `see DCM ADR-023 §6` does not count while
# `DCM evaluates the policy` still does.
POINTER = re.compile(r"\b(DCM|DAV)\s+(ADR-\d{3}|repo\b|repository\b)", re.I)


# IDENTIFIER-SAFE: a rewrite must never touch an ADR/DR NAME. `DR-UDLM-DCM-001` is an identity, not
# prose, and substituting inside it produced `DR-UDLM-control-plane-001` — a dangling link the link
# gate caught and three stale citations it could not (a bare identifier in prose resolves to
# nothing, and nothing checks that). Any future rewrite pass must protect these before substituting.

# A DOCUMENT-LEVEL EXEMPTION. Some decision records are ABOUT an implementation — ADR-008 records
# the split of one repository into a substrate and an implementation, and the peer test it defines
# needs a concrete peer to be applied against. Generalizing such a document erases what it decides.
#
# The marker is a sentence the AUTHOR writes, not a filename pattern, so claiming the exemption is a
# deliberate act visible in the diff — and one that says WHY, since the marker is prose rather than a
# flag. Note the framing paragraph itself names the implementation several times: without this, the
# gate penalises exactly the fix it should reward.
DOC_EXEMPT = re.compile(
    r"names (DCM|DAV|an implementation) throughout, and that is not the defect"
    r"|this (ADR|document) is ABOUT (DCM|DAV|an implementation)"
    r"|IMP-001 (exempt|exemption)",
    re.I)


def violations():
    out = []
    paths = []
    for d in SCAN_DIRS:
        for ext in ("*.md", "*.json", "*.yaml"):
            paths += glob.glob(os.path.join(d, "**", ext), recursive=True)
    for path in sorted(p for p in set(paths) if not any(sk in p for sk in SKIP)):
        rel = os.path.relpath(path, ROOT)
        body = open(path, encoding="utf-8", errors="ignore").read()
        if DOC_EXEMPT.search(body):
            continue                          # the document declares itself about an implementation
        for i, line in enumerate(body.splitlines(), 1):
            probe = POINTER.sub("", line)
            if IMPLS.search(probe) and not EXEMPT.search(line):
                out.append((rel, i, line.strip()[:110]))
    return out


def _key(text):
    """The baseline stores a HASH of the line, never the line.

    Storing the text made the baseline a second copy of spec content — and the estate-token gate
    caught it doing exactly that, flagging a denylisted token the baseline had copied out of a
    document. A baseline is an identity ledger, not an archive: it needs to recognise a line, not
    reproduce it."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def main():
    found = violations()
    baseline = {}
    if os.path.exists(BASELINE):
        baseline = yaml.safe_load(open(BASELINE, encoding="utf-8")) or {}
    # keyed on (file, text) rather than line number: a reference that merely MOVED within its file is
    # the same debt, and keying on the line would fail CI for an unrelated edit above it.
    known = {(v["file"], v["hash"]) for v in baseline.get("known", [])}

    new, still = [], 0
    for rel, ln, text in found:
        if (rel, _key(text)) in known:
            still += 1
        else:
            new.append((rel, ln, text))

    fixed = len(known) - still

    print(f"implementation-neutrality: {len(found)} implementation reference(s) in the normative tier "
          f"({still} baselined, {len(new)} new)")
    if fixed > 0:
        print(f"  {fixed} baseline entr(y/ies) no longer present — shrink the baseline (STALE)")
    for rel, ln, text in new:
        print(f"  FAIL [IMP-001] {rel}:{ln} — names an implementation in a normative sentence")
        print(f"       {text}")
        print(f"       If this is an example, say so on the line. If it is a requirement, it belongs "
              f"to the implementation, not the spec.")

    # self-test: both arms must behave, or this proves only that the walk ran.
    probe_hit = IMPLS.search("DCM evaluates the policy") and not EXEMPT.search("DCM evaluates the policy")
    probe_ok = EXEMPT.search("DCM realizes this (non-normative example)")
    probe_doc = DOC_EXEMPT.search("This ADR names DCM throughout, and that is not the defect IMP-001 exists to catch.")
    probe_nodoc = not DOC_EXEMPT.search("DCM evaluates the policy and returns a decision.")
    probe_ptr = not IMPLS.search(POINTER.sub("", "trust is never self-declared (DCM ADR-022)"))
    probe_still = IMPLS.search(POINTER.sub("", "DCM evaluates the policy, see DCM ADR-022"))
    if not probe_hit:
        print("FAIL [IMP-SELF] a bare normative reference did not trip the check")
        new.append(("self-test", 0, ""))
    if not probe_ok:
        print("FAIL [IMP-SELF] a marked non-normative reference was not exempted")
        new.append(("self-test", 0, ""))
    if not probe_doc:
        print("FAIL [IMP-SELF] a document declaring itself about an implementation was not exempted")
        new.append(("self-test", 0, ""))
    if not probe_nodoc:
        print("FAIL [IMP-SELF] an ordinary sentence claimed the document-level exemption — the "
              "marker is too loose, and any file could opt out")
        new.append(("self-test", 0, ""))
    if not probe_ptr:
        print("FAIL [IMP-SELF] a qualified pointer (`DCM ADR-022`) was treated as prose")
        new.append(("self-test", 0, ""))
    if not probe_still:
        print("FAIL [IMP-SELF] a line with BOTH prose and a pointer stopped being caught — the "
              "pointer strip is masking real references")
        new.append(("self-test", 0, ""))

    if new:
        print(f"FAILED — {len(new)} new implementation reference(s)")
        return 1
    print("OK — no new implementation reference in the normative tier")
    return 0


if __name__ == "__main__":
    sys.exit(main())
