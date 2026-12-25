"""Measure what the checks catch and miss. Every number in the readme comes from here."""
from copy import deepcopy
from datetime import date

from .checks import check
from .extract import Cell, LossRun, read_date

STUDY_COLUMNS = ("paid", "incurred")      # printed in every setup, so the setups can be compared


def grade(planted, runs):
    """For each planted error: named (the right claim and reason), held (goes to a person, cause not named) or missed."""
    results = []
    for error in planted:
        run = runs[error["doc"]]
        verdicts, rows, document = check(run)
        hits = [i for i, c in enumerate(run.claims) if c.get("claim_no") == error["claim"]]
        if any(f.row in hits and f.check == error["kind"] for f in rows):
            result = "named"
        elif error["kind"] == "Unknown column":
            result = "named" if any(f.check == "Unknown column" for f in document) else "missed"
        elif error["kind"] == "Missing claim":
            result = "held" if any(f.check == "Claim count does not match" for f in document) else "missed"
        else:
            result = "held" if hits and all(verdicts[i].outcome != "pass" for i in hits) else "missed"
        results.append({**error, "result": result})
    return results


def outcomes(runs):
    counts = {"pass": 0, "review": 0, "unconfirmed": 0}
    for run in runs.values():
        for verdict in check(run)[0]:
            counts[verdict.outcome] += 1
    return counts


def setup(base, reserve, totals):
    """The same claims, with or without a printed reserve column and printed totals."""
    claims = deepcopy([c for c in base.claims if not c.get("recovery")])
    kept = [n for n in ("paid", "reserve", "incurred") if reserve or n != "reserve"]
    for claim in claims:
        for name in ("reserve", "recovery"):
            if name not in kept:
                claim.cells.pop(name, None)
    sums = {n: sum(c.get(n) for c in claims) for n in kept}
    stated = {n: Cell(str(v), v, "total row") for n, v in sums.items()} if totals else {}
    return LossRun("study", claims, stated, None, base.period, base.valued, [])


def changed_digits(text):
    for at, old in enumerate(text):
        if old.isdigit():
            for new in "0123456789":
                if new != old:
                    yield text[:at] + new + text[at + 1:]


def study_amounts(base):
    """Change one digit at a time, in every paid and incurred amount, every possible way."""
    results = []
    for reserve in (True, False):
        for totals in (True, False):
            run = setup(base, reserve, totals)
            tried = named = held = 0
            for i, claim in enumerate(run.claims):
                for name in STUDY_COLUMNS:
                    cell = claim.cells[name]
                    right = cell.value
                    for text in changed_digits(str(right)):
                        cell.value = int(text)
                        _, rows, document = check(run)
                        tried += 1
                        if any(f.row == i for f in rows):
                            named += 1
                        elif document:
                            held += 1
                    cell.value = right
            results.append({"reserve_printed": reserve, "totals_printed": totals, "claims": len(run.claims),
                            "tried": tried, "named": named, "total_only": held, "unnoticed": tried - named - held})
    return results


def study_dates(base):
    run = deepcopy(base)
    tried = noticed = 0
    for i, claim in enumerate(run.claims):
        for name in ("loss_date", "reported_date"):
            cell = claim.cells[name]
            right: date = cell.value
            for text in changed_digits(cell.raw):
                cell.value = read_date(text)
                tried += 1
                noticed += any(f.row == i for f in check(run)[1])
            cell.value = right
    return {"claims": len(run.claims), "tried": tried, "noticed": noticed, "unnoticed": tried - noticed}
