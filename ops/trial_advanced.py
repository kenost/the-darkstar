#!/usr/bin/env python3
"""Run one saved advanced-paper assignment through the current writer/reviewer without publishing."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import publish  # noqa: E402


def trial_paper(issue, index):
    article = issue["articles"][index]
    if article["kind"] != "analysis":
        raise ValueError("Selected article is not an advanced analysis assignment")
    source = article["source"]
    response = requests.get(f'https://arxiv.org/pdf/{source["id"]}', headers=publish.HEADERS, timeout=30)
    response.raise_for_status()
    if not response.content.startswith(b"%PDF") or len(response.content) > 12_000_000:
        raise ValueError("Source PDF is missing or unexpectedly large")
    extracted = subprocess.run(["pdftotext", "-raw", "-", "-"], input=response.content,
                               capture_output=True, timeout=25, check=True).stdout.decode(errors="replace")
    abstract = re.search(r"(?ims)^\s*ABSTRACT\s*$\s*(.*?)^\s*1\.?\s+Introduction\b", extracted)
    if not abstract:
        response = requests.get(f'https://arxiv.org/abs/{source["id"]}', headers=publish.HEADERS, timeout=30)
        response.raise_for_status()
        abstract = re.search(r'<blockquote[^>]*class="abstract[^" ]*"[^>]*>\s*(?:<span[^>]*>.*?</span>)?\s*(.*?)</blockquote>', response.text, re.S | re.I)
        if not abstract:
            raise ValueError("Could not identify the source abstract in PDF or arXiv page")
        abstract_text = publish.clean(re.sub(r"<[^>]+>", " ", abstract.group(1)))
    else:
        abstract_text = publish.clean(abstract.group(1))
    bibliography_ids = publish.bibliography_arxiv_ids(extracted, source["id"])
    cited = [record for record in article.get("supporting_sources", [])
             if record["id"] in bibliography_ids]
    return {**source, "abstract": abstract_text,
            "fulltext_excerpt": publish.paper_evidence_excerpt(extracted),
            "bibliography_ids": bibliography_ids, "cited_research": cited}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue", required=True, help="Saved YYYY-MM-DD issue")
    parser.add_argument("--index", type=int, required=True, help="Zero-based article position")
    parser.add_argument("--output", type=Path, required=True, help="Private local trial JSON path")
    args = parser.parse_args()
    issue = json.loads((publish.ISSUES / f"{args.issue}.json").read_text())
    original = issue["articles"][args.index]
    paper = trial_paper(issue, args.index)
    previous = [entry for entry in publish.prior_issues() if entry["date"] != args.issue]
    articles, _, _ = publish.draft_and_review([paper], previous, False,
                                               assigned_kinds=("analysis",))
    output = {"issue": args.issue, "paper_id": paper["id"],
              "source_packet_chars": len(paper["fulltext_excerpt"]),
              "original": {k: original.get(k) for k in ("title", "deck", "body", "equations", "supporting_sources")},
              "trial": {k: articles[0].get(k) for k in ("title", "deck", "body", "equations", "supporting_sources")}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    print(f"Audited trial saved to {args.output}; public issue was not changed")


if __name__ == "__main__":
    main()
