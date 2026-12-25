from datetime import date

import pytest

from trustcheck.checks import check
from trustcheck.extract import Cell, Claim, LossRun, read, read_date, read_money
from trustcheck.generate import build
from trustcheck.measure import grade


def claim(number="A1", paid=100, reserve=50, recovery=0, incurred=150, status="Open", loss=date(2025, 3, 1), reported=date(2025, 3, 4)):
    values = {"claim_no": number, "loss_date": loss, "reported_date": reported, "status": status,
              "paid": paid, "reserve": reserve, "recovery": recovery, "incurred": incurred}
    return Claim({k: Cell(str(v), v, "test") for k, v in values.items() if v is not ...})


def run(*claims, totals=None, count=None, unknown=()):
    stated = {k: Cell(str(v), v, "test") for k, v in (totals or {}).items()}
    return LossRun("test", list(claims), stated, count, (date(2025, 1, 1), date(2025, 12, 31)), date(2026, 3, 31), list(unknown))


def names(findings):
    return [f.check for f in findings]


def test_a_row_that_adds_up_passes():
    assert check(run(claim()))[0][0].outcome == "pass"


def test_recovery_is_taken_off():
    assert check(run(claim(recovery=30, incurred=120)))[0][0].outcome == "pass"


@pytest.mark.parametrize("change, expected", [
    (dict(incurred=160), "Row does not add up"),
    (dict(paid=None), "Unreadable value"),
    (dict(reported=date(2025, 2, 1)), "Impossible date"),
    (dict(loss=date(2026, 5, 1), reported=date(2026, 5, 2)), "Impossible date"),
    (dict(loss=date(2024, 5, 1)), "Outside the policy period"),
    (dict(status="Closed"), "Status conflicts with amount"),
])
def test_each_row_check(change, expected):
    verdicts, rows, _ = check(run(claim(**change)))
    assert verdicts[0].outcome == "review" and expected in names(rows)


def test_a_worked_out_reserve_is_not_proof():
    verdicts, _, _ = check(run(claim(reserve=..., recovery=...)))
    assert verdicts[0].outcome == "unconfirmed"


def test_printed_totals_confirm_a_worked_out_reserve():
    good = run(claim(reserve=..., recovery=...), totals={"paid": 100, "incurred": 150})
    bad = run(claim(reserve=..., recovery=...), totals={"paid": 90, "incurred": 150})
    assert check(good)[0][0].outcome == "pass"
    assert check(bad)[0][0].outcome == "review"


def test_a_bad_total_holds_the_whole_document():
    verdicts, rows, document = check(run(claim(), claim("A2"), totals={"paid": 999}))
    assert not rows and names(document) == ["Total does not match"]
    assert {v.outcome for v in verdicts} == {"review"}


def test_a_known_bad_row_does_not_hold_the_others():
    verdicts, _, document = check(run(claim(incurred=170), claim("A2"), totals={"incurred": 300}))
    assert not document and [v.outcome for v in verdicts] == ["review", "pass"]


def test_only_the_repeat_is_flagged():
    verdicts, _, document = check(run(claim(), claim(), totals={"paid": 100, "incurred": 150}, count=1))
    assert not document and [v.outcome for v in verdicts] == ["pass", "review"]


@pytest.mark.parametrize("raw, value", [("1,234", 1234), ("$50", 50), ("0", 0), ("1,2O", None), ("12,34", None), ("", None)])
def test_money(raw, value):
    assert read_money(raw) == value


def test_impossible_calendar_date_is_unreadable():
    assert read_date("02/30/2025") is None


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    out = {}
    for planted in (True, False):
        folder = tmp_path_factory.mktemp("samples")
        errors = build(folder, planted)
        out[planted] = errors, {p.stem[-1]: read(p) for p in folder.iterdir()}
    return out


def test_two_page_pdf_and_spreadsheet_keep_their_sources(samples):
    runs = samples[False][1]
    assert len(runs["B"].claims) == 20
    assert runs["B"].claims[15].cells["paid"].source.startswith("page 2")
    assert runs["D"].claims[0].cells["claim_no"].source.startswith("cell A")


def test_error_free_documents_raise_no_false_alarm(samples):
    for name, r in samples[False][1].items():
        _, rows, document = check(r)
        assert rows == []
        assert names(document) == (["Unknown column"] if name == "G" else [])


def test_the_three_known_misses(samples):
    errors, runs = samples[True]
    missed = [e["kind"] for e in grade(errors, runs) if e["result"] == "missed"]
    assert missed == ["Wrong description", "Plausible wrong date", "Amounts on the wrong claim"]
