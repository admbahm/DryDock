import hashlib,json
from pathlib import Path as P
def rows(f):return [json.loads(x) for x in P(f).read_text().splitlines()]
runs=rows('executions.jsonl')
tests=rows('selection.jsonl')
bins={t.split()[1]:t.split()[2] for t in P('binaries.tsv').read_text().splitlines()}
assert len(runs)==59 and len(tests)==35 and len(bins)==10
assert len(set(r['name'] for r in runs))==len(runs)
for r in runs:
 assert r['exit']==0 and hashlib.sha256(P(r['output']).read_bytes()).hexdigest()==r['raw_sha256']
 if 'expected' in r:
  assert bins[P(r['argv'][0]).name]==r['before']==r['after']
  t=next(s for s in tests if s['name']==r['name'])
  assert sorted(t['starts'])==sorted(t['passes'])==r['expected'] and t['matched'] and not t['skipped_or_empty']
  print(t['name'],len(t['passes']),'matched',r['exit'])
assert sum(x['name'].startswith('repeat-') for x in tests)==20
assert sum(sum('/' not in z for z in x['passes']) for x in tests if x['name'].startswith('independent-'))==10
assert [x.split()[1] for x in P('child-exits.tsv').read_text().splitlines()]==['4']*8
assert 'scratch_removed=True' in P('cleanup.txt').read_text()
print('All command digests, binary identities and expected test names reconciled.')
