#!/usr/bin/env python3
"""Guard: UDLM carries no per-posture value table (row 140).

Row 140: UDLM ships the profile mechanism, not the postures. A profile-governed setting is defined
once, in its owning document, by name and value shape; what each standard posture requires is the
UDLM Profile Set's (croadfeldt/udlm-profiles), never this repo's. Ruling 14 of the 2026-12-04
sweep (register row 197) applied that to the end, so a per-posture table is now always a finding.

This check finds every **profile table** — a Markdown table with >=3 profile names as column
headers or first-column labels — and every **profile block** — a fenced code block with >=3 profile
names as YAML keys (`  homelab: ...`). The YAML form is how the credential and audit value tables
went unseen while the Markdown form was checked. Any hit outside ALWAYS_OK fails.

Exit 0 = no per-posture table; 1 = a table or block found, a missing index, or a detector that
fails its own probe.
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(REPO, "registry", "profile-settings-index.md")

# The six standard postures. UDLM no longer ships them as records (row 140: they are the UDLM Profile
# Set's), so the one place this repo names the set is the settings index; read it from there rather
# than restate it — a hardcoded copy once said `minimal` where the set says `homelab` and the
# detector under-counted.
PROFILES = sorted(re.search(r"`((?:[a-z]+ \| )+[a-z]+)` profiles",
                            open(INDEX, encoding="utf-8").read()).group(1).split(" | "))
# Every surface a profile value table can live on. This read docs/spec and registry only, so a
# table in a flow, a guide or a design doc was invisible — and those are exactly the documents that
# reach for a per-profile table to illustrate something, then quietly become its second home.
SCOPE = ["docs/spec", "registry", "docs/flows", "docs/guides", "docs/design", "docs/authoring"]
# The master scaling table + the index itself legitimately enumerate profiles.
# A deliberate exception names the file and the reason. None today: the Profile Scaling Table in
# design-priorities shows only the direction each dimension runs, so it names no posture.
ALWAYS_OK = set()
def _cells(line):
    return [c.strip().strip("`").lower() for c in line.split("|")]


def count_profile_tables(lines):
    """A profile table has >=3 profile names as column headers OR as first-column row labels.
    Catches both the column-style (| setting | minimal | dev | ...) and the row-style
    (| minimal | ... | / | dev | ... |) — the latter is the A5 case."""
    count, i, n = 0, 0, len(lines)
    while i < n:
        if not lines[i].lstrip().startswith("|"):
            i += 1
            continue
        # gather the contiguous table block
        j = i
        rows = []
        while j < n and lines[j].lstrip().startswith("|"):
            rows.append(_cells(lines[j]))
            j += 1
        # header cells (row 0) and first-column labels (all rows), minus separator rows
        header = set(rows[0]) if rows else set()
        first_col = {r[1] for r in rows if len(r) > 1 and not set(r[1]) <= set("-: ")}
        if sum(p in header for p in PROFILES) >= 3 or sum(p in first_col for p in PROFILES) >= 3:
            count += 1
        i = j
    return count


def count_profile_blocks(lines):
    """A profile block is a fenced code block that keys >=3 profile names, e.g. `  homelab: P30D`."""
    count, inside, keys = 0, False, set()
    for line in lines:
        if line.lstrip().startswith("```"):
            if inside and len(keys) >= 3:
                count += 1
            inside, keys = not inside, set()
            continue
        if inside:
            m = re.match(r"\s*([a-z]+):", line)
            if m and m.group(1) in PROFILES:
                keys.add(m.group(1))
    return count


def main():
    if not os.path.exists(INDEX):
        # A missing index is a FAILURE, not a pass: the posture names are read from it.
        print(f"FAILED — the profile-settings index is missing ({os.path.relpath(INDEX, REPO)})")
        return 1

    found = {}  # rel -> count of profile-table rows
    for d in SCOPE:
        base = os.path.join(REPO, d)
        if not os.path.isdir(base):
            continue
        for root, _dirs, files in os.walk(base):
            for f in files:
                if not f.endswith(".md"):
                    continue
                rel = os.path.relpath(os.path.join(root, f), REPO)
                try:
                    lines = open(os.path.join(root, f), encoding="utf-8").read().splitlines()
                except (OSError, UnicodeDecodeError):
                    continue
                n = count_profile_tables(lines) + count_profile_blocks(lines)
                if n:
                    found[rel] = n

    bad = {r: c for r, c in found.items() if r not in ALWAYS_OK}
    print(f"profile-tables: {len(bad)} docs carry a per-posture value table or block "
          f"({len(found) - len(bad)} accepted in ALWAYS_OK).")
    for rel in sorted(found):
        tag = "accepted" if rel in ALWAYS_OK else "FAIL"
        print(f"  [{tag}] {rel} — {found[rel]} table(s)/block(s)")
    # Self-test: the detector must see a profile table at all. It reported "0 unindexed" for
    # months while returning 0 unconditionally, and those two facts are indistinguishable from the
    # outside — a gate that cannot fail and a repo with nothing to report print the same line.
    st = []
    probe = ["| setting | " + " | ".join(PROFILES) + " |",
             "|---|" + "---|" * len(PROFILES)]
    if not count_profile_tables(probe):
        st.append("PROF-SELF the detector does not recognise a table over the six canonical "
                  "profiles — every scan would be vacuous")
    if count_profile_tables(["| setting | value |", "|---|---|"]):
        st.append("PROF-SELF the detector fires on a table that is not profile-shaped")
    if not count_profile_blocks(["```yaml"] + [f"  {p}: PT1H" for p in PROFILES] + ["```"]):
        st.append("PROF-SELF the detector does not recognise a YAML block keyed by the profiles")
    if count_profile_blocks(["```yaml", "  a: 1", "  b: 2", "  c: 3", "```"]):
        st.append("PROF-SELF the detector fires on a YAML block that is not profile-shaped")
    for m in st:
        print(f"  FAIL {m}")

    if bad:
        print("\nUDLM sets no value per posture (row 140). Replace each table with the setting's name "
              "and value shape, list the setting in registry/profile-settings-index.md, and say the "
              "UDLM Profile Set states what each posture requires. To accept one deliberately, name "
              "it in ALWAYS_OK with the reason.")
        return 1
    if st:
        return 1
    print("OK — no per-posture value table or block in this repo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
