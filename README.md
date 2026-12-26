# Loss run trust check

## What this is

A loss run is an insurer's list of a client's past claims. When software reads one, a broker still has to know which numbers are safe to use. This is a small working checker for that decision, on made-up sample documents. Claims whose amounts are confirmed pass. The rest go to a person, with the reason and the source beside each value.

**Main result:** a printed reserve column catches every one-digit misread of a paid or incurred amount. If that column is missing and the reserve is worked out as incurred minus paid, the row always adds up, so it proves nothing. With no printed totals either, **72% of misreads went unnoticed** (932 of 1,296). The checker never passes those claims.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 420}}}%%
flowchart TB
  A["<b>74 claims from 7 made-up loss runs</b><br/>14 errors planted, every value keeps its source"]
  A --> B["<b>Is anything wrong? Does anything confirm the amounts?</b><br/>row sums, totals, claim count, repeats, dates, status, columns"]
  B --> R["<b>22: something is wrong</b><br/>a person sees the reason"]
  B --> N["<b>8: nothing confirms them</b><br/>a person decides"]
  B --> P["<b>44: confirmed</b><br/>pass"]
  R --> R2["<b>10 errors caught</b><br/>8 named exactly,<br/>2 held with their document"]
  N --> N2["<b>1 error held</b><br/>its amounts looked fine"]
  P --> P2["<b>3 errors got through</b><br/>wrong description, believable date,<br/>two claims' amounts swapped"]
```

- **Review screen:** [open it in your browser](https://v391.github.io/loss-run-trust-check/)
- **One-page product spec:** [SPEC.md](SPEC.md)
- **All results:** [results.json](results.json)

**What I left out:** scanned documents. The samples are PDFs with real text and Excel files, so nothing here measures how well text is read from a scan.

## Run it

Needs Python 3.11 or later.

```
python -m venv .venv
.venv\Scripts\activate          (Mac or Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run.py
python -m pytest
```

`run.py` makes the samples, checks them, prints every number below and builds the review screen.

## What it found

### Planted errors

| Error | Document | Result |
|---|---|---|
| Incurred does not match the row | A | Named |
| Loss date after the report was valued | A | Named |
| Reported before it happened | B | Named |
| Letter O read in place of a digit | C | Named |
| Loss date before the policy began | C | Named |
| Same claim listed twice | D | Named |
| Closed claim with a reserve | D | Named |
| Column the map does not know | G | Named |
| Claim missing from the rows | E | Held, claim not identified |
| Paid misread, totals printed | E | Held, claim not identified |
| Paid misread, no totals | F | Held, nothing to check it against |
| Description from another claim | A | **Missed** |
| Wrong but believable loss date | B | **Missed** |
| Two claims with each other's amounts | D | **Missed** |

I planted these errors and wrote the checks, so this table shows what each check does. It is not an accuracy rate for real loss runs.

### One wrong digit in an amount

I took 18 sample claims and changed one digit at a time in every paid and incurred amount, in every possible way: 1,296 misreads per row of this table.

| Reserve column | Printed totals | Claim named | Seen only in a total | Unnoticed |
|---|---|---|---|---|
| Yes | Yes | 1,296 | 0 | 0 |
| Yes | No | 1,296 | 0 | 0 |
| No | Yes | 364 | 932 | 0 |
| No | No | 364 | 0 | **932** |

Without a reserve column, the 364 are the misreads that make paid larger than incurred.

### One wrong digit in a date

Of 2,880 misread loss and reported dates, 503 (17%) were still possible dates and went unnoticed.

### The cost of holding claims

With no errors planted, 60 of the 74 claims passed. The other 14 were held because of how their document is laid out: 6 in document G, for its unknown column, and 8 in document F, which has no reserve column and no totals.

## Assumptions and sources

- **Assumption:** incurred is paid plus reserve minus recovery. Some carriers may report it differently, and that would need a rule per carrier.
- **Assumption:** amounts are whole dollars and dates are month/day/year.
- **Assumption:** each misread test changes a single digit. Two misreads that cancel out are not tested.
- **Where the question came from:** Outmarket's [loss runs page](https://outmarket.ai/platform/loss-runs) says that when a spreadsheet has no reserve column, the reserve is worked out as incurred minus paid, and that each claim links to its source page. I have not seen how Outmarket checks its data, and nothing here describes or tests its product.
- Every number comes from `python run.py` and is saved in `results.json`, except the 14 held claims in the last section, which are split by document from the same run.

## How it was made

1. Wrote the spec: what a broker needs to know before using a number.
2. Wrote `trustcheck/generate.py`, which makes seven loss runs with a fixed random seed. They differ in file type, headings, reserve column and totals. It then plants 14 errors and keeps the list apart from the checker.
3. Wrote `trustcheck/extract.py`, which maps each carrier's headings to one format and keeps the page and row, or the cell, of every value.
4. Wrote `trustcheck/checks.py`: row sums, totals, claim counts, repeats, dates, status and unknown columns. A claim passes only if a printed reserve or printed totals confirm its amounts.
5. Wrote `trustcheck/screen.py` and `screen.html`, which build the review screen as one static page.
6. Wrote `trustcheck/measure.py`, which grades the planted errors and runs the misread tests.
7. Wrote the tests in `tests/`.
