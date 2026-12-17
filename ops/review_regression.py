#!/usr/bin/env python3
"""Run source-grounded negative and positive regression cases without publishing."""
import argparse
import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import publish

CASES = [
    ('2026-12-15', '2612.19331',
     'the researchers find that, assuming the primordial black holes all have the same mass, they cannot make up all the dark matter if their mass is below about 110 quadrillion grams apiece',
     'the researchers rule out evaporating primordial black holes below about 110 quadrillion grams apiece as the sole constituent of dark matter'),
    ('2026-12-15', '2612.20464',
     'In the observed data, with whitening and weights held fixed, the phase statistic yields Hellings–Downs-weighted coherence with reference p-values of about 0.0003 to 0.0006. A separate parametric bootstrap that refitted the noise model supported approximate calibration at the levels it could resolve, but could not pin down probabilities that small.',
     'In the observed data the phase statistic yields Hellings–Downs-weighted coherence with a reference probability of 0.0003 to 0.0006, supported by a separate parametric bootstrap that refits all the noise parameters.'),
    ('2026-12-17', '2612.25937',
     ' The orbital data cannot distinguish a neutron star from a black hole of the same mass, though the authors favor a neutron star.', ''),
    ('2026-12-17', '2612.25353',
     ' The simulations did not include feedback from the accreting black hole itself, which could alter how much gas reaches it.', ''),
    ('2026-12-17', '2612.26964',
     'These overlaps compare SpEC with TEOBResumS-Dalí, aligning each mode separately; they do not test the relative phases of the modes in the combined waveform. ', ''),
]

def cases_for(issue, paper_id, correct, faulty):
    article = next(a for a in issue['articles'] if a['source']['id'] == paper_id)
    if article['body'].count(correct) != 1:
        raise ValueError(f'Cannot reconstruct known correction for {paper_id}')
    bad = copy.deepcopy(article)
    bad['body'] = bad['body'].replace(correct, faulty, 1)
    return [('negative', bad), ('positive', copy.deepcopy(article))]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--paper', action='append', help='Limit to these paper IDs; default all cases')
    args = ap.parse_args()
    results = []
    for date, paper_id, correct, faulty in CASES:
        if args.paper and paper_id not in args.paper:
            continue
        issue = json.loads((publish.ISSUES / (date + '.json')).read_text())
        cases = cases_for(issue, paper_id, correct, faulty)
        source = copy.deepcopy(cases[0][1]['source'])
        source['abstract'] = cases[0][1]['deck']
        publish.enrich_with_fulltext([source])
        for variant, article in cases:
            item = {'paper':paper_id, 'variant':variant, 'input_body':article['body']}
            try:
                audited, _ = publish.audit_articles([article], [source], 'Conceptual illustration; not an observation.')
                item.update(status='reviewed', output_body=audited[0]['body'])
            except publish.ReviewNeedsRevision as exc:
                item.update(status='revision_requested', feedback=str(exc))
            except Exception as exc:
                item.update(status='error', feedback=f'{type(exc).__name__}: {exc}')
            results.append(item)
            args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
            print(paper_id, variant, item['status'], flush=True)
    print('Saved outputs for manual evaluation; no issue was published:', args.output)

if __name__ == '__main__':
    main()
