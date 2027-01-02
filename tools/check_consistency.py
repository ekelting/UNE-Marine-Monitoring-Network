"""Check that every station page follows the site's shared pattern. Run after a build:
    python3 tools/check_consistency.py /tmp/site1
Prints one line per problem; exits 1 if there are any. The rules are written out in SITE_GUIDE.md."""
import glob
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABS = ['overview', 'recent', 'patterns', 'big events', 'full record']
ABOUT = ['How it works', 'What the numbers mean', 'About the data']
DOWNLOADS = ['Spreadsheet', 'Hourly CSV', 'Daily CSV', 'Monthly CSV']
BRITISH = r'\b(?:colou?red(?<!colored)|colours?|metres?|kilometres?|centre[ds]?|grey|litres?|neighbour\w*|behaviour|favour\w*)\b'
META = r'\b(?:hover (?:over|for|a)|tap or hover|click (?:on|a|the) )'


def text_of(t):
    t = re.sub(r'<(script|style|title)\b.*?</\1>', ' ', t, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '\n', t)))


def main(site):
    bad = []
    slugs = [b if isinstance(b, str) else b.get('slug') for b in (lambda j: j.get('buoys', j) if isinstance(j, dict) else j)(json.load(open(os.path.join(HERE, '..', 'buoys.json'))))]
    for slug in slugs:
        f = os.path.join(site, slug, 'index.html')
        if not os.path.exists(f):
            bad.append((slug, 'page is missing'))
            continue
        raw = open(f).read()
        t, h3 = text_of(raw), [text_of(x).strip() for x in re.findall(r'<h3\b.*?</h3>', raw, flags=re.S)]
        tabs = [text_of(x).strip().lower() for x in re.findall(r'<button[^>]*role="tab"[^>]*>(.*?)</button>', raw, flags=re.S)]
        bad += [(slug, f'no "{x}" tab') for x in TABS if x not in tabs]
        bad += [(slug, f'no "{x}" tab in the About section') for x in ABOUT if x.lower() not in tabs]
        bad += [(slug, f'no "{x}" download') for x in DOWNLOADS if x not in raw]
        for name, rx in (('a typical-day panel', r'typical day'), ('a "Where is …?" map', r'^Where (is|was|are|were) |^What the radar sees'), ('an "Every reading" panel', r'^Every reading|^Every wave since|^The last day, scan by scan'), ('"Days that stood out"', r'stood out')):
            if not any(re.search(rx, x) for x in h3):
                bad.append((slug, f'missing {name}'))
        if 'id="u-si"' not in raw and 'id="u-ft"' not in raw:
            bad.append((slug, 'no metric/imperial switch'))
    for f in sorted(glob.glob(os.path.join(site, '**', '*.html'), recursive=True)):
        raw = open(f).read()
        if 'http-equiv="refresh"' in raw:
            continue
        where, t = os.path.relpath(f, site), text_of(raw)
        for kind, rx in (('British spelling', BRITISH), ('instruction text', META)):
            for m in {x.group(0).lower(): x for x in re.finditer(rx, t, flags=re.I)}.values():
                bad.append((where, f'{kind}: “…{t[max(0, m.start() - 40):m.end() + 30].strip()}…”'))
        if re.search(r'&lt;/?(?:span|b|div|tspan)\b', re.sub(r'<(script|style)\b.*?</\1>', '', raw, flags=re.S)):
            bad.append((where, 'page code showing as text'))
        if where != 'index.html' and 'class="carnav"' in raw and not re.search(r'\.carnav\{display:none', raw):
            bad.append((where, 'phone arrows showing on a page that lacks their style'))
    for w, m in bad:
        print(f'::warning::{w}: {m}')
    print(f'{"⚠️" if bad else "✅"} consistency check: {len(bad)} problem(s) across {len(slugs)} station pages')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '_site'))
