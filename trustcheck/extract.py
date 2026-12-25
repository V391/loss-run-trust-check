"""Read a loss run into one schema. Every value keeps the place it came from."""
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pdfplumber
from openpyxl import load_workbook

# The column map: what carriers call a field -> what we call it.
COLUMN_MAP = {
    "claim_no": ["claim number", "claim #", "claim no", "claim no."],
    "loss_date": ["loss date", "date of loss", "dol"],
    "reported_date": ["reported", "date reported", "report date"],
    "description": ["description", "cause", "cause of loss"],
    "status": ["status", "open/closed"],
    "paid": ["paid", "total paid"],
    "reserve": ["reserve", "o/s reserve", "outstanding reserve"],
    "recovery": ["recovery", "subrogation"],
    "incurred": ["incurred", "total incurred"],
}
KNOWN = {name: ours for ours, names in COLUMN_MAP.items() for name in names}
MONEY = ("paid", "reserve", "recovery", "incurred")
DATES = ("loss_date", "reported_date")


@dataclass
class Cell:
    raw: str
    value: object          # None when it could not be read
    source: str            # "page 2, row 4" or "cell F12"


@dataclass
class Claim:
    cells: dict
    unknown: dict = field(default_factory=dict)   # columns the map does not know
    page: int = 0
    box: tuple = ()

    def get(self, name):
        return self.cells[name].value if name in self.cells else None

    @property
    def reserve_worked_out(self):
        return "reserve" not in self.cells


@dataclass
class LossRun:
    name: str
    claims: list
    totals: dict
    stated_count: int | None
    period: tuple | None
    valued: date | None
    unknown_columns: list


def read_money(raw):
    text = str(raw).strip().replace("$", "")
    if not re.fullmatch(r"-?(\d{1,3}(,\d{3})+|\d+)", text):
        return None
    return int(text.replace(",", ""))


def read_date(raw):
    try:
        return datetime.strptime(str(raw).strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def read_cell(name, raw, source):
    raw = "" if raw is None else str(raw).strip()
    value = read_money(raw) if name in MONEY else read_date(raw) if name in DATES else (raw or None)
    return Cell(raw, value, source)


def pdf_rows(path):
    lines, rows = [], []
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, 1):
            lines += (page.extract_text() or "").splitlines()
            for table in page.find_tables():
                for i, (cells, row) in enumerate(zip(table.extract(), table.rows)):
                    where = [f"page {number}, table row {i + 1}"] * len(cells)
                    rows.append((cells, where, number, row.bbox))
    return lines, rows


def xlsx_rows(path):
    sheet = load_workbook(path, data_only=True).active
    lines, rows = [], []
    for row in sheet.iter_rows():
        filled = [c for c in row if c.value is not None]
        if len(filled) == 1:
            lines.append(str(filled[0].value))
        elif filled:
            rows.append(([c.value for c in row], [f"cell {c.coordinate}" for c in row], 0, ()))
    return lines, rows


def find(pattern, lines):
    return next((m for line in lines if (m := re.search(pattern, line))), None)


def read(path):
    path = Path(path)
    lines, rows = pdf_rows(path) if path.suffix == ".pdf" else xlsx_rows(path)
    columns, claims, totals, unknown = [], [], {}, []
    for cells, where, page, box in rows:
        names = [str(c or "").strip().lower() for c in cells]
        if sum(n in KNOWN for n in names) >= 4:                       # a heading row
            columns = [KNOWN.get(n) or f"?{str(c).strip()}" for n, c in zip(names, cells)]
            unknown = [c[1:] for c in columns if c.startswith("?")]
            continue
        if names[0] == "total":
            totals = {c: read_cell(c, v, w) for c, v, w in zip(columns, cells, where) if c in MONEY}
            continue
        known = {c: read_cell(c, v, w) for c, v, w in zip(columns, cells, where) if not c.startswith("?")}
        extra = {c[1:]: Cell(str(v), read_money(v), w) for c, v, w in zip(columns, cells, where) if c.startswith("?")}
        claims.append(Claim(known, extra, page, box))

    period = find(r"Policy period: (\S+) to (\S+)", lines)
    valued = find(r"Valued as of: (\S+)", lines)
    count = find(r"Claims listed: (\d+)", lines)
    return LossRun(path.name, claims, totals, int(count[1]) if count else None,
                   (read_date(period[1]), read_date(period[2])) if period else None,
                   read_date(valued[1]) if valued else None, unknown)
