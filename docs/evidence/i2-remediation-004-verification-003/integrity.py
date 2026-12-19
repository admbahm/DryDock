from pathlib import Path as P
import subprocess as sp,hashlib,sys,json
v=P(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*a):return sp.check_output(['git',*a])
def check(f,root=P('.'),rev=None,exclude=''):
 n=0
 for row in f.read_text().splitlines():
  h,p=row.split(None,1)
  if p==exclude:continue
  b=git('show',rev+':'+p) if rev else (root/p).read_bytes()
  assert sha(b)==h,p
  n+=1
 print(f.name,root,rev,n,'verified')
if __name__=='__main__':
 assert git('rev-parse','HEAD').decode().strip()=='5102d99b7a88d806c5bd24af25f88aacdfae3c22'
 assert git('diff','--binary','HEAD')==(v/'candidate.diff').read_bytes()
 assert git('diff','--cached')==b''
 check(v/'frozen.sha256',v)
 check(v/'before.sha256',exclude='internal/storage/ownership_test.go')
 check(v/'source.sha256')
 for name in ['i2-remediation-004-verification-002','i2-remediation-004-local','i2-remediation-004-verification-001','i2-linux-q01-001','i2-independent-verification-003','i2-remediation-003','i2-remediation-001','i2-macos-q02-001','i2-macos-q02-002']:
  d=P('docs/evidence')/name
  check(d/'manifest.sha256',d)
  if name.startswith('i2-macos'):
   check(d/'frozen.sha256',d)
   check(d/'source.sha256',rev='db741204')
  if name=='i2-linux-q01-001':check(d/'source.sha256',rev='e1aa2fe')
  if name=='i2-independent-verification-003':check(d/'checkpoint.sha256',rev='f687329')
  if name=='i2-remediation-004-local':
   check(d/'source.sha256',exclude='internal/storage/ownership_test.go')
   print('Original ownership_test.go changed prior to 002. Original 004 packet and 001 stopped record preserved.')
 for virt,real in json.loads((v/'independent-overlay.json').read_text())['Replace'].items():
  assert not P(virt).exists() and git('show','HEAD:'+str(P(real).relative_to(P.cwd())))==P(real).read_bytes()
  print(P(real).name,sha(P(real).read_bytes()))
