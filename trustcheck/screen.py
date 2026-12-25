"""Build the review screen: one static page, with a picture of the source row beside each PDF claim."""
import json
from pathlib import Path

import pdfplumber
from PIL import Image

from .checks import LABEL, check

SCALE = 150 / 72


def crop_rows(root, name, run, wanted):
    """Save heading + row pictures for the claims a person will look at."""
    folder = root / "docs" / "sources"
    folder.mkdir(parents=True, exist_ok=True)
    pictures = {}
    with pdfplumber.open(root / "samples" / run.name) as pdf:
        pages = {}
        for i in wanted:
            claim = run.claims[i]
            if claim.page not in pages:
                page = pdf.pages[claim.page - 1]
                pages[claim.page] = (page.to_image(resolution=150).original.convert("RGB"), page.find_tables()[0].rows[0].bbox)
            image, head = pages[claim.page]
            strips = [image.crop([int(v * SCALE) + pad for v, pad in zip(box, (-2, -1, 3, 2))]) for box in (head, claim.box)]
            joined = Image.new("RGB", (strips[0].width, sum(s.height for s in strips)), "white")
            joined.paste(strips[0], (0, 0))
            joined.paste(strips[1], (0, strips[0].height))
            file = f"{name}-{i + 1}.png"
            joined.save(folder / file, optimize=True)
            pictures[i] = f"sources/{file}"
    return pictures


def write_screen(root, runs):
    root = Path(root)
    documents = []
    for name, run in runs.items():
        verdicts, _, document = check(run)
        wanted = [i for i, v in enumerate(verdicts) if v.outcome != "pass"]
        pictures = crop_rows(root, name, run, wanted) if run.name.endswith(".pdf") else {}
        claims = []
        for i, (claim, verdict) in enumerate(zip(run.claims, verdicts)):
            cells = [[LABEL[k], c.raw, c.source] for k, c in claim.cells.items()]
            cells += [[k, c.raw, c.source] for k, c in claim.unknown.items()]
            if claim.reserve_worked_out and None not in (claim.get("paid"), claim.get("incurred")):
                cells.append(["reserve", f"{claim.get('incurred') - claim.get('paid'):,}", "worked out, not printed"])
            claims.append({"id": f"{name}-{i + 1}", "number": claim.cells["claim_no"].raw, "outcome": verdict.outcome,
                           "reasons": [[f.check, f.message] for f in verdict.reasons], "cells": cells, "picture": pictures.get(i)})
        documents.append({"name": name, "file": run.name, "notes": [[f.check, f.message] for f in document], "claims": claims})
    data = json.dumps(documents).replace("<", "\\u003c")
    template = (Path(__file__).parent / "screen.html").read_text(encoding="utf-8")
    (root / "docs" / "index.html").parent.mkdir(exist_ok=True)
    (root / "docs" / "index.html").write_text(template.replace("/*DATA*/[]", data), encoding="utf-8")
