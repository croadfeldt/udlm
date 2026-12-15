#!/usr/bin/env python3
"""A natural key in the form two keys are compared in (RHY-009, row 205).

A writer may spell a MAC key as the source printed it: six pairs split by colons or by hyphens, or twelve hex
digits, in any case. Matching compares keys as strings, so a reader takes each MAC key to one canonical form,
lowercase with colons, before it compares. Two spellings of one address then merge into one entity.
Every other scheme is compared as written.

    canonical(scheme, value) -> the value to compare
    python3 natural_key.py --self-test
"""
import re
import sys

MAC_SCHEMES = ("mac", "gateway_mac")
_HEX = re.compile(r"^[0-9a-f]{12}$")


def canonical(scheme, value):
    if scheme not in MAC_SCHEMES or not isinstance(value, str):
        return value
    digits = re.sub(r"[:-]", "", value).lower()
    if not _HEX.match(digits):
        return value                      # not a MAC; the record schema refuses it, and nothing is guessed here
    return ":".join(digits[i:i + 2] for i in range(0, 12, 2))


def self_test():
    cases = [(("mac", "52:54:00:AB:12:37"), "52:54:00:ab:12:37"), (("mac", "52-54-00-ab-12-37"), "52:54:00:ab:12:37"),
             (("gateway_mac", "525400AB1237"), "52:54:00:ab:12:37"), (("mac", "52:54:00:ab:12:37"), "52:54:00:ab:12:37"),
             (("serial", "AB-12"), "AB-12")]
    bad = 0
    for (scheme, value), want in cases:
        got = canonical(scheme, value)
        bad += got != want
        print(("  ok   " if got == want else "  FAIL ") + f"{scheme} {value!r} -> {got!r}")
    print(f"natural-key self-test: {len(cases)} case(s), {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else 0)
