import sys, pymupdf as f
from collections import Counter
def chars(path, i):
    p = f.open(path)[i]; raw = p.get_text('rawdict')
    return [(c['c'], tuple(round(v) for v in c['bbox'])) for b in raw['blocks'] if b['type'] == 0 for l in b['lines'] for s in l['spans'] for c in s['chars']]
for i in (0, 1):
    a, b = chars(sys.argv[1], i), chars(sys.argv[2], i)
    ca, cb = Counter(a), Counter(b)
    print('page', i, len(a), len(b))
    print('  only old:', list((ca - cb).items())[:10])
    print('  only new:', list((cb - ca).items())[:10])
