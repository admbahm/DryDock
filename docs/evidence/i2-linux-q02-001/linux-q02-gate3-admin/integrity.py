from pathlib import Path
import subprocess as sp,json,hashlib,os,datetime,sys
root=Path('/Users/adam/dev/cross/DryDock')
ext=Path('/Users/adam/Documents/ChatGPT/DryDockUpdate/q02-macos-003-external')
os.chdir(root)
r1=Path('docs/q02-macos-harness')
r2=Path('docs/q02-macos-harness-r2')
packet=Path('docs/evidence/i2-macos-q02-003')
candidate='ecfc0e5004d780156f4c25be1798c59a1641cd08'
freeze='0224138bbebe0600e798dfee9272d9a55863d4d34492318d4dc76bc9a673a4b0'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(ok,label):
 if not ok:raise ValueError(label)
def integrity(f):
 def record(*args):print(*args,file=f,flush=True)
 def git(*args):return sp.check_output(['git',*args],text=True).strip()
 for k,v in [('HEAD',candidate),('HEAD^{tree}','cf0cef6039ac9cb0ff062deecfc6cd9eac29bc13'),('HEAD^','381993d0f6e026738cec5c05a833669e838a8751')]:
  check(git('rev-parse',k)==v,k);record(k,v)
 check(git('branch','--show-current')=='feat/i2-persistent-control-plane' and not git('status','--porcelain','-uno'),'branch/changes')
 record(git('status','-sb'))
 def verify(m,d):
  entries=set()
  for line in m.read_text().splitlines():
   h,n=line.split(maxsplit=1)
   if m.parent.name=='original-focused' and n=='focused_review_test.go':n+='.txt'
   p=d/n
   check(n not in entries and not p.is_symlink() and sha(p)==h,str(p))
   entries.add(n)
  record(m,len(entries),'OK')
  return entries
 for d,h in [(r1,'e0081a902cd1f65f86b3c7bdce88a50da26bae72288e430d0d88fc5d404fd795'),(r2,freeze)]:
  m=d/'frozen.sha256'
  check(sha(m)==h,str(m));record(h)
  check(verify(m,d)|{m.name}==set(os.listdir(d)),str(d))
 for name,n in [('candidate',57),('preserve',38),('source',21)]:
  check(len(verify(r2/(name+'.sha256'),root))==n,name)
 lists=[Path(x) for x in (r2/'history.txt').read_text().splitlines()]
 check(len(lists)==28 and sum(len(verify(m,m.parent)) for m in lists)==614,'history')
 record('Integrity OK',datetime.datetime.now(datetime.timezone.utc))
import shutil,re
archive=Path('docs/evidence/i2-macos-q02-003-external')
disp=Path('docs/evidence/i2-macos-q02-003-disposition.md')
report=Path('docs/evidence/i2-macos-q02-003-review-001.txt')
original=Path('/Users/adam/.codex/attachments/f7bcbe9e-70a9-44a5-9068-678ec459d624/Pasted text.txt')
plan=Path('docs/q02-macos-review')
status=[Path(x) for x in ['README.md','docs/HANDOFF.md','docs/decisions.md','docs/roadmap.md','docs/progress.md','docs/requirement-traceability.md']]
def git(*args):return sp.check_output(['git',*args]).decode().strip()
def verify_archives():
 for d,h,count,name in [(r1,'e0081a902cd1f65f86b3c7bdce88a50da26bae72288e430d0d88fc5d404fd795',15,'frozen'),(r2,freeze,17,'frozen'),(plan,'fa2af72a1063bac0632682d144d812bea8aad0b9ee7091a09f920c4951c65b9a',5,'review'),(packet,'116511f087604ad3ee4a662b73fdad2fb32c6aac10ba8b6ff8b100fc50f872df',59,'manifest'),(ext,'ee76c257122f4de3565c7d96f90b4058cf9f317e974e66615cfe3fbe60f02628',9,'manifest'),(archive,'ee76c257122f4de3565c7d96f90b4058cf9f317e974e66615cfe3fbe60f02628',9,'manifest')]:
  m=d/(name+'.sha256')
  check(sha(m)==h,m)
  names=set()
  for line in m.read_text().splitlines():
   val,n=line.split('  ',1)
   check(n not in names and not (d/n).is_symlink() and sha(d/n)==val,n)
   names.add(n)
  check(len(names)==count and names|{m.name}==set(os.listdir(d)),d)
 check(report.read_bytes()==original.read_bytes(),'review')
 for p in r2.iterdir():check(sha(p)==sha(packet/p.name),p)
 delta=[]
 for name in ['candidate','source','preserve']:
  for line in (r2/(name+'.sha256')).read_text().splitlines():
   h,n=line.split('  ',1)
   if name=='candidate':
    check(hashlib.sha256(sp.check_output(['git','show',candidate+':'+n])).hexdigest()==h,n)
    if sha(Path(n))!=h:delta.append(n)
   else:check(sha(Path(n))==h,n)
 check(sorted(delta)==['docs/HANDOFF.md','docs/decisions.md'],delta)
 hist=(r2/'history.txt').read_text().splitlines()
 count=0
 for n in hist:
  print(n,sha(Path(n)))
  m=Path(n)
  for line in m.read_text().splitlines():
   h,x=line.split(maxsplit=1)
   if m.parent.name=='original-focused' and x=='focused_review_test.go':x+='.txt'
   check(sha(m.parent/x)==h,x);count+=1
 print(m,sha(m))
 check(len(hist)==28 and count==614,'history')
 print('Archives, candidate, source and history verified. Candidate document delta',delta)
files=sorted(status+[disp,report]+[p for d in [r1,r2,plan,packet,archive] for p in d.iterdir()])
def compare(ref):
 for p in files:
  check(sp.check_output(['git','show',ref+':'+str(p)])==p.read_bytes(),p)
 print('exact file bytes',ref,len(files))

admin='1d986c5019a88cc60b31a583e6fc3b72ca669e85'
lp=Path('docs/q02-linux-review')
pkg=Path('docs/q02-linux-harness')
ix=Path('docs/evidence/README.md')
check(git('rev-parse','HEAD')==admin and git('rev-parse','HEAD^')==candidate and git('rev-parse','HEAD^{tree}')=='bc123b1597b6f91eee1fec3fbb3f0c4979ded1fd','identity')
verify_archives()
compare('HEAD')
check(sha(lp/'review.sha256')=='a6b59db0e78dd53410061194c5a0031c6b1febaa06ddc388ca563819b0980b63','plan')
for m,d in [(lp/'review.sha256',lp),(lp/'inputs.sha256',root)]:
 for line in m.read_text().splitlines():
  h,n=line.split('  ',1)
  check(sha(d/n)==h,n)
 print(m,len(m.read_text().splitlines()))
row="| [i2-macos-q02-003](i2-macos-q02-003/manifest.sha256) | PASS accepted on macOS only (5 schedules, 13 subtests). [Owner disposition](i2-macos-q02-003-disposition.md) · [Independent review](i2-macos-q02-003-review-001.txt) · [External records](i2-macos-q02-003-external/manifest.sha256). Linux Q02 outstanding. |\n"
old=sp.check_output(['git','show','HEAD:docs/evidence/README.md']).decode()
i=old.index('| [i2-remediation-004-local]')
updated=old[:i]+row+old[i:]

check(ix.read_text()==updated and git('diff','--name-only')==str(ix) and not git('diff','--cached','--name-only'),'A-01')
manifest=pkg/'frozen.sha256'
check(sha(manifest)=='2aa7912eaf70f04174c5f92f8f0adf83eea85f1475cd0178ab1bc951359cd741','freeze')
names=set()
for line in manifest.read_text().splitlines():
 h,n=line.split('  ',1)
 check(n not in names and not (pkg/n).is_symlink() and sha(pkg/n)==h,n)
 names.add(n)
check(len(names)==14 and names|{manifest.name}==set(os.listdir(pkg)),'inventory')
for name in ['source.sha256','candidate.sha256','overlay.go.txt','acceptance.md']:check(sha(pkg/name)==sha(r2/name),name)
check(sha(pkg/'cases.json')==sha(lp/'cases.json'),'cases')
for p in [lp/'review.sha256',manifest,ix,packet/'manifest.sha256',archive/'manifest.sha256',r1/'frozen.sha256',r2/'frozen.sha256']: print(p,sha(p))
print(candidate,admin,git('status','-sb'))
print('PASS 28 historical lists / 614 entries, 57 parent, 21 source, 38 preservation, 118 administrative, 14 harness, A-01')

