"""Decide which extracted claims are safe to use.

A claim passes only when something independent confirms its amounts: its own row adds up using a
printed reserve, or the document's printed totals match the rows. Everything else goes to a person.
"""
from collections import Counter
from dataclasses import dataclass, field

from .extract import DATES, MONEY

LABEL = {"claim_no": "claim number", "loss_date": "loss date", "reported_date": "reported date", "description": "description",
         "status": "status", "paid": "paid", "reserve": "reserve", "recovery": "recovery", "incurred": "incurred"}


@dataclass
class Finding:
    check: str
    message: str
    row: int | None = None      # None: about the whole document


@dataclass
class Verdict:
    outcome: str                # "pass", "review" (something is wrong) or "unconfirmed" (nothing to check it against)
    reasons: list = field(default_factory=list)


def expected_incurred(claim):
    parts = [claim.get("paid"), claim.get("reserve"), claim.get("recovery") if "recovery" in claim.cells else 0]
    return None if None in parts else parts[0] + parts[1] - parts[2]


def check_rows(run):
    found = []
    seen = Counter(c.get("claim_no") for c in run.claims)
    first = {}
    for i, claim in enumerate(run.claims):
        def flag(check, message):
            found.append(Finding(check, message, i))

        for name in (*MONEY, *DATES, "claim_no"):
            if name in claim.cells and claim.get(name) is None:
                flag("Unreadable value", f"The {LABEL[name]} reads '{claim.cells[name].raw}', which is not a valid value.")

        paid, incurred = claim.get("paid"), claim.get("incurred")
        if claim.reserve_worked_out:
            if None not in (paid, incurred) and incurred < paid:
                flag("Row does not add up", f"Paid ({paid:,}) is more than incurred ({incurred:,}), so the reserve would be negative.")
        elif not run.unknown_columns:
            expected = expected_incurred(claim)
            if None not in (expected, incurred) and expected != incurred:
                flag("Row does not add up", f"Paid plus reserve minus recovery is {expected:,}, but incurred says {incurred:,}.")

        number = claim.get("claim_no")
        if number and seen[number] > 1:
            if number in first:
                flag("Duplicate claim", f"Claim {number} is already listed at {run.claims[first[number]].cells['claim_no'].source}.")
            first.setdefault(number, i)

        loss, reported = claim.get("loss_date"), claim.get("reported_date")
        if loss and reported and reported < loss:
            flag("Impossible date", f"Reported on {reported:%m/%d/%Y}, before the loss on {loss:%m/%d/%Y}.")
        if run.valued:
            for name, day in (("loss", loss), ("reported", reported)):
                if day and day > run.valued:
                    flag("Impossible date", f"The {name} date {day:%m/%d/%Y} is after the report was valued ({run.valued:%m/%d/%Y}).")
        if loss and run.period and not run.period[0] <= loss <= run.period[1] and not (run.valued and loss > run.valued):
            flag("Outside the policy period", f"The loss date {loss:%m/%d/%Y} is not between {run.period[0]:%m/%d/%Y} and {run.period[1]:%m/%d/%Y}.")

        if (claim.get("status") or "").lower() == "closed" and (claim.get("reserve") or 0) > 0:
            flag("Status conflicts with amount", f"The claim is closed but still has a reserve of {claim.get('reserve'):,}.")
    return found


def explained_by_rows(run, column, gap, rows):
    """True when problems already found in single rows account for the whole gap in a total."""
    total = 0
    for f in rows:
        claim = run.claims[f.row]
        if f.check == "Duplicate claim":
            total -= claim.get(column) or 0
        elif f.check == "Row does not add up" and column == "incurred" and not claim.reserve_worked_out:
            total += expected_incurred(claim) - claim.get("incurred")
    return bool(total) and total == gap


def check_document(run, rows):
    found = []
    for name in run.unknown_columns:
        values = [c.unknown[name].value for c in run.claims]
        gaps = [None if None in (expected_incurred(c), c.get("incurred")) else c.get("incurred") - expected_incurred(c)
                for c in run.claims]
        hint = " Adding it to paid makes every row add up, so it is probably part of paid." if values == gaps else ""
        found.append(Finding("Unknown column", f"The column '{name}' is not in the column map.{hint}"))

    for column, stated in run.totals.items():
        values = [c.get(column) for c in run.claims]
        if None in values:
            continue
        if stated.value is None:
            found.append(Finding("Total does not match", f"The total {LABEL[column]} reads '{stated.raw}', which is not an amount."))
            continue
        gap = stated.value - sum(values)
        if gap and not explained_by_rows(run, column, gap, rows):
            side = "less" if gap > 0 else "more"
            found.append(Finding("Total does not match", f"The rows add up to {sum(values):,} {LABEL[column]}, {abs(gap):,} {side} than the printed total of {stated.value:,}."))

    if run.stated_count is not None:
        repeats = sum(f.check == "Duplicate claim" for f in rows)
        if run.stated_count != len(run.claims) - repeats:
            found.append(Finding("Claim count does not match", f"The document says {run.stated_count} claims, but {len(run.claims) - repeats} were read."))
    return found


def confirmed(run, claim):
    """Is there anything independent to check this claim's amounts against?"""
    if not claim.reserve_worked_out:
        return True
    return "paid" in run.totals and "incurred" in run.totals


def check(run):
    rows = check_rows(run)
    document = check_document(run, rows)
    verdicts = []
    for i, claim in enumerate(run.claims):
        own = [f for f in rows if f.row == i]
        if own or document:
            verdicts.append(Verdict("review", own))
        elif not confirmed(run, claim):
            verdicts.append(Verdict("unconfirmed", [Finding(
                "Nothing to check against",
                "No reserve column and no printed totals. A reserve worked out as incurred minus paid always adds up, so it proves nothing.", i)]))
        else:
            verdicts.append(Verdict("pass"))
    return verdicts, rows, document
