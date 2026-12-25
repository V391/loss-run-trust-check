"""python run.py: make the samples, check them, measure the checks and build the review screen."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trustcheck.extract import read
from trustcheck.generate import build
from trustcheck.measure import grade, outcomes, study_amounts, study_dates
from trustcheck.screen import write_screen

ROOT = Path(__file__).parent


def read_all(folder):
    return {p.stem[-1]: read(p) for p in sorted(Path(folder).glob("sample-loss-run-*"))}


def main():
    planted = build(ROOT / "samples")
    runs = read_all(ROOT / "samples")
    with TemporaryDirectory() as folder:
        build(folder, planted=False)
        clean = read_all(folder)

    results = {
        "documents": len(runs), "claims": sum(len(r.claims) for r in runs.values()),
        "outcomes": outcomes(runs), "planted": grade(planted, runs),
        "clean_claims": sum(len(r.claims) for r in clean.values()), "clean_outcomes": outcomes(clean),
        "amount_misreads": study_amounts(clean["B"]), "date_misreads": study_dates(clean["B"]),
    }
    (ROOT / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    write_screen(ROOT, runs)

    print(f"{results['claims']} claims in {results['documents']} sample documents: {results['outcomes']}")
    print(f"Same documents with no errors: {results['clean_outcomes']}")
    for r in results["planted"]:
        print(f"  {r['result']:7} {r['doc']}  {r['kind']}: {r['what']}")
    print("One wrong digit in a paid or incurred amount:")
    for s in results["amount_misreads"]:
        print(f"  reserve {'printed' if s['reserve_printed'] else 'missing'}, totals {'printed' if s['totals_printed'] else 'missing'}: "
              f"{s['tried']} tried, {s['named']} named, {s['total_only']} seen only in a total, {s['unnoticed']} unnoticed")
    print(f"One wrong digit in a date: {results['date_misreads']}")


if __name__ == "__main__":
    main()
