"""Sums up the Lighthouse scores in a table, in the GitHub Actions run summary.

Reads lighthouse-report/manifest.json (written by lhci with upload to the file
system) and writes the table to $GITHUB_STEP_SUMMARY, or to standard output.

Usage: python ci/lighthouse_summary.py lighthouse-report
"""
import json
import os
import sys
from urllib.parse import urlparse

manifest = json.load(open(os.path.join(sys.argv[1], 'manifest.json'), encoding='utf-8'))
columns = [('performance', 'Performance'), ('accessibility', 'Accessibility'),
           ('best-practices', 'Best practices'), ('seo', 'SEO')]
lines = ['### Lighthouse scores (simulated phone)', '',
         '| Page | ' + ' | '.join(label for _, label in columns) + ' |',
         '|---|' + '---:|' * len(columns)]
for entry in manifest:
    if not entry.get('isRepresentativeRun', True):
        continue
    path = urlparse(entry['url']).path or '/'
    scores = entry.get('summary', {})
    lines.append('| `%s` | ' % path + ' | '.join(
        '%d' % round(scores[key] * 100) if scores.get(key) is not None else '—' for key, _ in columns) + ' |')
# audits that cost points, to know what to improve
details = []
for entry in manifest:
    report_path = entry.get('jsonPath')
    if not report_path or not os.path.isfile(report_path):
        continue
    report = json.load(open(report_path, encoding='utf-8'))
    path = urlparse(entry['url']).path or '/'
    for key, label in columns:
        for ref in report['categories'][key]['auditRefs']:
            audit = report['audits'][ref['id']]
            if ref['weight'] > 0 and audit.get('score') is not None and audit['score'] < 0.9:
                note = audit.get('displayValue') or audit.get('explanation') or ''
                details.append('| `%s` | %s | %s | %s |' % (path, label, audit['title'], str(note).replace('|', '/')[:120]))
if details:
    lines += ['', '#### What costs points', '', '| Page | Category | Audit | Detail |', '|---|---|---|---|'] + details
lines += ['', 'The full reports are in this run\'s **lighthouse-report** artifact.']
text = '\n'.join(lines) + '\n'
target = os.environ.get('GITHUB_STEP_SUMMARY')
if target:
    open(target, 'a', encoding='utf-8').write(text)
print(text)
