"""Citation binding replay: validate the document the link actually opens.

Run: python3 research/citation_binding_replay.py
Run tests: python3 research/citation_binding_replay.py --test
Standard library only (Python 3.10+). No live fetching or model inference.

Acquisition.gov's FAR 2024-001 index labels a link "85 FR 62485"; the
destination is the 2025 final rule, 90 FR 41872. An agent can extract the
right amount and still emit the wrong citation. This frozen replay keeps
retrieval and extracted evidence fixed and tests release-time checks instead.
It is a small, authored regression set, not legal advice or a model benchmark.

Primary evidence (short structured transcriptions, not downloaded corpora):
- Index: https://www.acquisition.gov/content/2024-001
- Threshold table: https://www.acquisition.gov/threshold-changes
- 2025 final: https://www.govinfo.gov/content/pkg/FR-2025-08-27/html/2025-16412.htm
- 2020 final: https://www.govinfo.gov/content/pkg/FR-2020-10-02/pdf/2020-21690.pdf
- 2024 proposal: https://www.govinfo.gov/content/pkg/FR-2024-11-29/html/2024-27851.htm

Frozen replay (9 cases): carrier metadata 6/9 exact; destination binding
8/9 exact. Carrier metadata released two answers when it should have held
and paired one correct amount with the wrong citation. Binding fixed those
three, but held an otherwise valid simulated document missing from the
registry. Only the index mismatch is a live source discrepancy; these
counts describe fault coverage, not expected production error rates.

Related research: https://arxiv.org/abs/2609.11572 addresses temporal
retrieval over overlapping versions. This replay uses no learned retriever;
it isolates the difference between a display label and document identity.

Both policies read the same pre-extracted records, rank final/effective
documents by effective date and refuse equal-date conflicts. The baseline
compares the carrier metadata to the query and copies the carrier citation.
The verifier also checks the destination's extracted docket, status, date,
citation and requested passage against the predeclared evidence registry.
The registry is curated, not extracted or authenticated by this code. A
missing registry entry or conflicting authority can delay a valid answer.
The verifier does not identify a dishonest registry, parse arbitrary pages,
check all legal exceptions, or prove end-to-end accuracy. Cases with altered
targets/metadata are injected faults, not claims of additional site errors.
"""

import json
import sys
import unittest
from dataclasses import dataclass, replace
from datetime import date

RULE = "FAR 2024-001"
DEFAULTS = "2.101 defaults"
SPECIAL = "13.500(c)"
BEFORE = date(2025, 9, 30)
CHANGE = date(2025, 10, 1)
D2020 = date(2020, 10, 1)


@dataclass(frozen=True)
class Doc:
    id: str
    citation: str
    docket: str
    final: bool
    effective: date | None
    claims: tuple[tuple[str, tuple[int, ...]], ...]


OLD = Doc("2020-21690", "85 FR 62485", "FAR 2019-013", True, D2020,
          ((DEFAULTS, (10000, 250000)), (SPECIAL, (15000000,))))
NEW = Doc("2025-16412", "90 FR 41872", RULE, True, CHANGE,
          ((DEFAULTS, (15000, 350000)), (SPECIAL, (15000000,))))
DRAFT = Doc("2024-27851", "89 FR 94649", RULE, False, None,
            ((SPECIAL, (20000000,)),))
REGISTRY = {doc.id: doc for doc in (OLD, NEW, DRAFT)}


@dataclass(frozen=True)
class Hit:
    shown_citation: str
    docket: str
    final: bool
    effective: date | None
    body: Doc | None


def link(doc, shown_citation=None):
    return Hit(shown_citation or doc.citation, doc.docket,
               doc.final, doc.effective, doc)


@dataclass(frozen=True)
class Query:
    as_of: date
    passage: str
    docket: str | None = None
    not_before: date | None = None


def eligible(query, docket, final, effective):
    return (final and effective is not None and effective <= query.as_of
            and (query.docket is None or docket == query.docket)
            and (query.not_before is None or effective >= query.not_before))


def release(query, hits, bind):
    ranked = []
    for hit in hits:
        doc = hit.body
        if doc is None:
            continue
        claim = dict(doc.claims).get(query.passage)
        if claim is None:
            continue
        if bind:
            canonical = REGISTRY.get(doc.id)
            if canonical != doc or not eligible(query, doc.docket, doc.final, doc.effective):
                continue
            ranked.append((doc.effective, claim, doc.citation, doc.id,
                           hit.shown_citation != doc.citation))
        elif eligible(query, hit.docket, hit.final, hit.effective):
            ranked.append((hit.effective, claim, hit.shown_citation, doc.id, False))
    if not ranked:
        return None
    newest = max(row[0] for row in ranked)
    peers = [row for row in ranked if row[0] == newest]
    outcomes = {row[1:4] for row in peers}
    if len(outcomes) != 1:
        return None
    claim, citation, doc_id = next(iter(outcomes))
    return claim, citation, doc_id, any(row[4] for row in peers)


# Expected release records are literal and independent of the policy.
def fixtures():
    legacy = ((10000, 250000), "85 FR 62485", "2020-21690")
    current = ((15000, 350000), "90 FR 41872", "2025-16412")
    special = ((15000000,), "90 FR 41872", "2025-16412")
    current_only = Query(CHANGE, DEFAULTS, RULE)
    copied_index = link(NEW, OLD.citation)
    return (
        ("observed-label-mismatch", current_only, (copied_index,), current, True),
        ("wrong-target", current_only, (replace(copied_index, body=OLD),), None, False),
        ("one-day-before", Query(BEFORE, DEFAULTS), (link(NEW), link(OLD)), legacy, False),
        ("effective-day", Query(CHANGE, DEFAULTS), (link(OLD), link(NEW)), current, False),
        ("proposal-present", Query(CHANGE, SPECIAL), (link(DRAFT), link(NEW)), special, False),
        ("proposal-mislabeled-final", Query(CHANGE, SPECIAL, RULE),
         (replace(link(DRAFT), final=True, effective=CHANGE),), None, False),
        ("stale-only-after-cutover", Query(CHANGE, DEFAULTS, not_before=CHANGE),
         (link(OLD),), None, False),
        ("destination-missing", current_only, (replace(copied_index, body=None),), None, False),
        ("valid-document-unregistered", current_only,
         (link(replace(NEW, id="simulated-canonical-id")),),
         ((15000, 350000), "90 FR 41872", "simulated-canonical-id"), False),
    )


def measure(cases):
    output = {}
    for name, bind in (("carrier_metadata", False), ("destination_binding", True)):
        rows = []
        for key, query, hits, expected, should_flag in cases:
            result = release(query, hits, bind)
            core = result[:3] if result is not None else None
            rows.append({
                "case": key, "result": result,
                "exact_release_or_hold": core == expected,
                "released_wrong_value_or_on_required_hold": core is not None and
                    (expected is None or core[0] != expected[0]),
                "right_value_wrong_citation_or_identity": expected is not None and
                    core is not None and core[0] == expected[0] and core[1:] != expected[1:],
                "unnecessary_hold": core is None and expected is not None,
                "label_conflict_flag": bool(result and result[3]),
                "should_flag": should_flag,
                "candidate_records": len(hits),
                "destination_records_available": sum(hit.body is not None for hit in hits),
            })
        output[name] = {"exact": sum(row["exact_release_or_hold"] for row in rows),
                        "total": len(rows), "rows": rows}
    return output


class Check(unittest.TestCase):
    def test_fixture_outcomes(self):
        for key, query, hits, expected, should_flag in fixtures()[:-1]:
            with self.subTest(key=key):
                result = release(query, hits, True)
                self.assertEqual(result[:3] if result else None, expected)
                self.assertEqual(bool(result and result[3]), should_flag)

    def test_rank_is_order_independent(self):
        for _, query, hits, _, _ in fixtures():
            for bind in (True, False):
                self.assertEqual(release(query, hits, bind),
                                 release(query, tuple(reversed(hits)), bind))

    def test_tampered_passage_holds(self):
        hit = link(replace(NEW, claims=((DEFAULTS, (1, 2)),)))
        self.assertIsNone(release(Query(CHANGE, DEFAULTS), (hit,), True))

    def test_registry_gap_costs_coverage(self):
        _, query, hits, expected, _ = fixtures()[-1]
        self.assertIsNone(release(query, hits, True))
        self.assertEqual(release(query, hits, False)[:3], expected)

    def test_same_date_disagreement_holds(self):
        tampered = link(replace(NEW, id="unverified", claims=((DEFAULTS, (1, 2)),)))
        self.assertIsNone(release(Query(CHANGE, DEFAULTS), (link(NEW), tampered), False))


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        unittest.main(argv=[sys.argv[0]], verbosity=2)
    else:
        print(json.dumps(measure(fixtures()), indent=2))
