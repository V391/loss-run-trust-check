"""Make the sample loss runs. Every carrier, claim and amount here is made up.

`build(folder, planted=True)` writes seven documents and returns the list of errors planted in them.
With `planted=False` the same documents are written with no errors. The checker never reads that list.
"""
import random
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

START, END, VALUED = date(2025, 1, 1), date(2025, 12, 31), date(2026, 3, 31)
KINDS = ["Slip and fall", "Water damage", "Rear-end collision", "Tool theft", "Back strain",
         "Hail damage", "Customer injury", "Kitchen fire", "Broken window", "Delivery damage"]

STANDARD = {"claim_no": "Claim Number", "loss_date": "Loss Date", "reported_date": "Reported", "description": "Description",
            "status": "Status", "paid": "Paid", "reserve": "Reserve", "recovery": "Recovery", "incurred": "Incurred"}
OTHER = {"claim_no": "Claim #", "loss_date": "Date of Loss", "reported_date": "Date Reported", "description": "Cause",
         "status": "Open/Closed", "paid": "Total Paid", "reserve": "O/S Reserve", "recovery": "Subrogation",
         "incurred": "Total Incurred"}


def without(headings, *names):
    return {k: v for k, v in headings.items() if k not in names}


# id, file type, headings, number of claims, prints totals
LAYOUTS = [
    ("A", "pdf", STANDARD, 10, True),
    ("B", "pdf", OTHER, 20, True),
    ("C", "pdf", STANDARD, 8, False),
    ("D", "xlsx", OTHER, 12, True),
    ("E", "xlsx", without(STANDARD, "reserve", "recovery"), 10, True),
    ("F", "xlsx", without(OTHER, "reserve", "recovery"), 8, False),
    ("G", "pdf", {**without(STANDARD, "incurred"), "expense": "Expense Paid", "incurred": "Incurred"}, 6, True),
]
MONEY = ["paid", "expense", "reserve", "recovery", "incurred"]


def make_claims(rng, doc_id, headings, count):
    claims = []
    for n in range(count):
        loss = START + timedelta(days=rng.randrange(0, 360))
        is_open = rng.random() < 0.45
        paid = rng.randrange(400, 48000)
        reserve = rng.randrange(1000, 30000) if is_open else 0
        recovery = rng.randrange(100, paid // 2 + 101) if "recovery" in headings and rng.random() < 0.25 else 0
        expense = rng.randrange(150, 4000) if "expense" in headings else 0
        claims.append({
            "claim_no": f"{doc_id}{rng.randrange(100000, 999999)}", "loss_date": loss,
            "reported_date": loss + timedelta(days=rng.randrange(0, 40)), "description": rng.choice(KINDS),
            "status": "Open" if is_open else "Closed", "paid": paid, "reserve": reserve, "recovery": recovery,
            "expense": expense, "incurred": paid + expense + reserve - recovery})
    return claims


def total_up(claims, headings):
    return {m: sum(c[m] for c in claims) for m in MONEY if m in headings}


def plant(docs):
    """Put known errors in. Totals were worked out first, so they still describe the correct rows."""
    planted = []

    def note(doc, row, kind, what):
        planted.append({"doc": doc, "claim": docs[doc]["claims"][row]["claim_no"] if row is not None else None,
                        "kind": kind, "what": what})

    a, b, c, d, e, f = (docs[k]["claims"] for k in "ABCDEF")

    a[2]["incurred"] += 900
    note("A", 2, "Row does not add up", "Incurred is 900 too high")
    a[6]["loss_date"] = VALUED + timedelta(days=45)
    a[6]["reported_date"] = VALUED + timedelta(days=50)
    note("A", 6, "Impossible date", "Loss date is after the report was valued")
    a[0]["description"], a[1]["description"] = "Hail damage", "Kitchen fire"
    note("A", 0, "Wrong description", "Cause of loss belongs to a different claim")

    b[4]["reported_date"] = b[4]["loss_date"] - timedelta(days=12)
    note("B", 4, "Impossible date", "Reported before it happened")
    b[9]["loss_date"] = b[9]["loss_date"].replace(day=1 if b[9]["loss_date"].day != 1 else 2)
    note("B", 9, "Plausible wrong date", "Loss date is wrong but still possible")

    c[3]["paid"] = f"{c[3]['paid']:,}"[:-1] + "O"
    note("C", 3, "Unreadable value", "A digit was read as the letter O")
    c[5]["loss_date"] = date(2024, 11, 18)
    note("C", 5, "Outside the policy period", "Loss date is before the policy began")

    d.insert(7, deepcopy(d[3]))
    note("D", 7, "Duplicate claim", "The same claim is listed twice")
    closed = next(i for i, x in enumerate(d) if x["status"] == "Closed" and i not in (3, 7))
    d[closed]["status"], d[closed]["reserve"] = "Closed", 5200
    d[closed]["incurred"] += 5200
    docs["D"]["totals"]["reserve"] += 5200
    docs["D"]["totals"]["incurred"] += 5200
    note("D", closed, "Status conflicts with amount", "Closed claim still has a reserve")
    x, y = 0, 1
    for m in ("paid", "reserve", "recovery", "incurred"):
        d[x][m], d[y][m] = d[y][m], d[x][m]
    note("D", x, "Amounts on the wrong claim", "Two claims have each other's amounts")

    gone = e.pop(5)
    planted.append({"doc": "E", "claim": gone["claim_no"], "kind": "Missing claim",
                    "what": "A claim in the total is not in the rows"})
    e[2]["paid"] += 3000
    note("E", 2, "Misread amount, reserve worked out", "Paid is 3,000 too high; totals are printed")

    f[4]["paid"] = max(100, f[4]["paid"] - 300)
    note("F", 4, "Misread amount, reserve worked out", "Paid is 300 too low; no totals are printed")

    planted.append({"doc": "G", "claim": None, "kind": "Unknown column",
                    "what": "An 'Expense Paid' column the column map does not know"})
    return planted


def show(value):
    if isinstance(value, date):
        return value.strftime("%m/%d/%Y")
    return f"{value:,}" if isinstance(value, int) else str(value)


def info_lines(doc_id, doc):
    lines = [f"SAMPLE DATA - Sample Carrier {doc_id} - Loss Run", f"Policy period: {show(START)} to {show(END)}",
             f"Valued as of: {show(VALUED)}"]
    if doc["totals"]:
        lines.append(f"Claims listed: {doc['count']}")
    return lines


def rows_of(doc):
    keys = list(doc["headings"])
    rows = [[c[k] for k in keys] for c in doc["claims"]]
    if doc["totals"]:
        rows.append(["Total" if i == 0 else doc["totals"].get(k, "") for i, k in enumerate(keys)])
    return list(doc["headings"].values()), rows


def write_pdf(path, doc_id, doc):
    head, rows = rows_of(doc)
    rows = [[show(v) for v in row] for row in rows]
    styles, story = getSampleStyleSheet(), []
    for line in info_lines(doc_id, doc):
        story.append(Paragraph(line, styles["Normal"]))
    story.append(Spacer(1, 12))
    chunks = [rows[i:i + 14] for i in range(0, len(rows), 14)]
    for i, chunk in enumerate(chunks):
        table = Table([head] + chunk)
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke)]))
        story += [table] + ([PageBreak()] if i < len(chunks) - 1 else [])
    SimpleDocTemplate(str(path), pagesize=landscape(letter), title=f"Sample loss run {doc_id}", invariant=1).build(story)


def write_xlsx(path, doc_id, doc):
    book = Workbook()
    sheet = book.active
    sheet.title = "Loss run"
    for line in info_lines(doc_id, doc):
        sheet.append([line])
    sheet.append([])
    head, rows = rows_of(doc)
    sheet.append(head)
    for row in rows:
        sheet.append([show(v) if isinstance(v, date) else v for v in row])
    book.save(path)


def build(folder, planted=True):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rng, docs = random.Random(7), {}
    for doc_id, kind, headings, count, has_totals in LAYOUTS:
        claims = make_claims(rng, doc_id, headings, count)
        docs[doc_id] = {"kind": kind, "headings": headings, "claims": claims, "count": count,
                        "totals": total_up(claims, headings) if has_totals else {}}
    errors = plant(docs) if planted else []
    for doc_id, doc in docs.items():
        path = folder / f"sample-loss-run-{doc_id}.{doc['kind']}"
        (write_pdf if doc["kind"] == "pdf" else write_xlsx)(path, doc_id, doc)
    return errors
