#!/usr/bin/env python3
"""Old edge forms are still accepted, and each is read as its new form (register row 205).

The fork changed what an edge record could say. Each would force a major at the next cut if
an old record stopped validating, so the old form stays legal as a deprecated alias. The new form
stays canonical: a writer uses it, and a reader turns the old form into it.

  (a) Machine.VM -> IPAddress written as `depends_on` (row 194 made it `binds_to`): read as `binds_to`.
  (b) Machine.VM -> VirtualNetwork written as `references` (row 195 made it `depends_on`): accepted and
      not walked, which is how it behaved before row 195.
  (c) `strength: hard` / `strength: soft` on a `depends_on` (row 199 made it `requirement`): read as
      `requirement: needs` / `requirement: uses`.
  (d) The rest of the list in registry/edge-types.yaml `deprecated_forms`, found by comparing every
      served spec with upstream's (tests/check_upstream_compat.py). These cases change the holder's
      class and keep the VM's fields, so the findings about fields (payload, dispatch) are set aside: a
      case is about the edge.
  (e) contained_by edges upstream released and row 193 removed (a fact kept in one place). Each is
      accepted as written and walked as before, until the major bundle (croadfeldt/udlm#72).

These are must-accept cases. Each record is judged by the conformance suite (the record schema
included) beside the worked examples, and must draw no finding. Then the edge reader
(registry/tools/edge_reading.py) must read the old form as the new one, and say it is deprecated.

Exit 0 = every case is accepted and read as its new form.
"""
import copy
import os
import sys
import warnings

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "registry", "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

# The requested record must-reject 054 carries is valid but for the one requirement it repeats. Drop that
# repeat and it is a clean base for each case.
BASE_CASE = os.path.join(ROOT, "registry", "examples", "must-reject", "054-edge-repeating-its-class-requirement.yaml")
IP_UUID = "a1c3e5f7-9b0d-4c2e-8f6a-0c2d4e6a8b93"
NET_UUID = "5d7f9b1c-3e4a-4f6b-9c1d-4e6a8b0c2d3f"
TARGET_TYPES = {IP_UUID: "IPAddress", NET_UUID: "VirtualNetwork"}


def base_record():
    rec = copy.deepcopy(yaml.safe_load(open(BASE_CASE, encoding="utf-8"))["record"])
    for e in rec["dependencies"]:
        e.pop("requirement", None)
    return rec


def case_a():
    rec = base_record()
    rec["dependencies"].append({"edge_type": "depends_on", "target_uuid": IP_UUID, "target_handle": "lab/net/ip/192.0.2.55",
                                "target_field": "address", "resolved_at": "2026-09-03T14:02:14Z"})
    return rec, len(rec["dependencies"]) - 1, {"edge_type": "binds_to", "requirement": "needs", "walked": True}


def case_b():
    rec = base_record()
    net = rec["dependencies"][1]
    net["edge_type"] = "references"
    return rec, 1, {"edge_type": "references", "requirement": None, "walked": False}


def case_c(strength, requirement, walked):
    def build():
        rec = base_record()
        rec["dependencies"].append({"edge_type": "depends_on", "target_uuid": "9f1b3d5e-7a8c-4b0d-9e4f-8b0c2d4e6a71",
                                    "target_handle": "lab/storage/vol/app-01-root", "relation": "disk",
                                    "strength": strength, "resolved_at": "2026-09-03T14:02:14Z"})
        return rec, len(rec["dependencies"]) - 1, {"edge_type": "depends_on", "requirement": requirement, "walked": walked}
    return build


def case_d(holder, written, target, want_type, want_req, walked):
    def build():
        rec = base_record()
        rec["resource_type"] = holder
        rec["type_ref"] = rec["type_ref"].replace("/Machine.VM/", f"/{holder}/")
        rec["dependencies"] = [{"edge_type": written, "target_uuid": OTHER_UUID, "resolved_at": "2026-09-03T14:02:14Z"}]
        TARGET_TYPES[OTHER_UUID] = target
        return rec, 0, {"edge_type": want_type, "requirement": want_req, "walked": walked}
    return build


OTHER_UUID = "7b2d4f6a-8c0e-4a1b-9d3f-5e7a9c1b3d5f"
CASES = [
    ("(a) Machine.VM -> IPAddress as depends_on is read as binds_to", case_a),
    ("(b) Machine.VM -> VirtualNetwork as references is accepted and not walked", case_b),
    ("(c) strength: hard is read as requirement: needs", case_c("hard", "needs", True)),
    ("(c) strength: soft is read as requirement: uses (not walked)", case_c("soft", "uses", False)),
    ("(d) Container -> Database as depends_on is read as binds_to",
     case_d("Container", "depends_on", "Database", "binds_to", "needs", True)),
    ("(d) IdentityEscrow -> Machine.BareMetalHost as binds_to is read as a depends_on it uses",
     case_d("IdentityEscrow", "binds_to", "Machine.BareMetalHost", "depends_on", "uses", False)),
] + [(f"(d) {h} -> {t} as references is accepted and not walked", case_d(h, "references", t, "references", None, False))
     for h, t in [("Workload", "Volume"), ("Workload", "Machine.VM"), ("Workload", "Machine.BareMetalHost"),
                  ("Workload", "KubernetesCluster"), ("CredentialRef", "Identity.ServiceAccount"),
                  ("CredentialRef", "Identity.Person"), ("SoftwarePackage", "Vulnerability"),
                  ("TestEvidence.VulnerabilityCheck", "VexStatement"), ("Volume", "Machine"), ("Volume.ZFS", "Machine")]] + [
    (f"(e) {h} -> {t} as contained_by is accepted and walked as before", case_d(h, "contained_by", t, "contained_by", "needs", True))
    for h, t in [("Identity.Person", "IdentityGroup"), ("Identity.ServiceAccount", "IdentityGroup"),
                 ("IPAddressPool", "VirtualNetwork"), ("Volume.ZFS", "Machine.BareMetalHost")]]


def accepted(record):
    """The conformance suite's findings on the case alone, judged beside the worked examples."""
    import conformance
    warnings.filterwarnings("ignore")
    ex = conformance.load_tree([os.path.join(ROOT, "registry", "examples")])
    return [f"{rule}: {detail}" for rule, where, detail in conformance.run(ex + [(record, "<case>")])["failures"]
            if where == "<case>" and (record["resource_type"] == "Machine.VM" or not rule.startswith(FIELD_RULES))]


# A (d) case keeps the VM's fields under another class, so the rules that judge fields against the class are set
# aside for it: the payload, and the dispatch receipt (DSP-002/003/004), which lists the fields that crossed.
FIELD_RULES = ("payload", "DSP-")


def read(record, index):
    """How the edge reader reads one edge, or the reason it cannot."""
    try:
        import edge_reading
    except ImportError as e:
        return None, f"no edge reader: {e}"
    r = edge_reading.read_edge(record["resource_type"], record["dependencies"][index],
                               TARGET_TYPES.get(record["dependencies"][index].get("target_uuid")))
    return r, None


def main():
    bad = 0
    for name, build in CASES:
        record, index, want = build()
        problems = accepted(record)
        reading, why = read(record, index)
        if why:
            problems.append(why)
        else:
            got = {k: reading.get(k) for k in want}
            if got != want:
                problems.append(f"read as {got}, want {want}")
            if not reading.get("deprecated"):
                problems.append("the old form is not reported as deprecated")
        bad += bool(problems)
        print(("  ok   " if not problems else "  FAIL ") + name + ("" if not problems else f" — {'; '.join(problems)[:300]}"))
    print(f"deprecated edge forms: {len(CASES)} must-accept case(s), {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
