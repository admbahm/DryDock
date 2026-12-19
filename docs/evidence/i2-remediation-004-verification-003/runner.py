import os,sys,subprocess as sp,json,tempfile,datetime,re,hashlib,shutil,signal,traceback
from pathlib import Path as P
v=P(__file__).resolve().parent
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def append(name,content):
 with (v/name).open('a') as f:f.write(content+'\n')
def require(ok,why):
 if not ok:raise RuntimeError(why)
ledger=v/'executions.jsonl'
ledger.touch(exist_ok=False)
work=P(tempfile.mkdtemp(prefix='dd004v3-',dir='/private/tmp'))
for d in ['cache','build','fixtures']: (work/d).mkdir()
env={k:os.environ[k] for k in ['HOME','PATH','USER','LANG'] if k in os.environ}
env.update(GOTOOLCHAIN='local',GOPROXY='off',GOSUMDB='off',GOWORK='off',GOFLAGS='',GOENV='off',GOCACHE=str(work/'cache'),TMPDIR=str(work/'build'),GOTELEMETRY='off')
plan=json.loads((v/'expected.json').read_text())
pkgs=['./internal/'+k for k in plan['full']]
bins={}
step='startup'
def record(name,cmd,tests=None,secs=300):
 global step
 step=name
 print(stamp(),name,flush=True)
 raw=v/(name+'.log')
 entry=dict(name=name,start=stamp(),argv=list(map(str,cmd)),output=raw.name)
 e=env.copy()
 if tests:
  e['TMPDIR']=str(work/'fixtures')
  entry['expected']=sorted(tests)
  entry['before']=sha(cmd[0])
  require(entry['before']==bins[cmd[0]],'pre-run binary mismatch')
 with raw.open('xb') as f:
  proc=sp.Popen(cmd,stdout=f,stderr=sp.STDOUT,env=e,start_new_session=True)
  try:code=proc.wait(timeout=secs)
  except sp.TimeoutExpired:
   os.killpg(proc.pid,signal.SIGKILL);code=proc.wait();entry['timeout']=True
 entry.update(end=stamp(),exit=code,raw_sha256=sha(raw))
 if tests: entry['after']=sha(cmd[0])
 append(ledger.name,json.dumps(entry))
 text=raw.read_text(errors='replace')
 if tests:
  starts=re.findall(r'^=== RUN\s+(\S+)',text,re.M)
  passes=re.findall(r'^\s*--- PASS: (\S+)',text,re.M)
  equal=sorted(starts)==sorted(passes)==sorted(tests)
  skip='--- SKIP:' in text or 'no tests to run' in text
  append('selection.jsonl',json.dumps(dict(name=name,expected=sorted(tests),starts=starts,passes=passes,matched=equal,skipped_or_empty=skip)))
  require(entry['before']==entry['after'],'binary changed')
  require(code==0 and '--- FAIL:' not in text and 'WARNING: DATA RACE' not in text,'test failure')
  require(equal and not skip and re.search('^PASS$',text,re.M),'missing or incomplete test evidence')
  if 'TestOwnershipLeaseSpansTransactionResolution' in tests:
   count=text.count('schedule 3 child contender exited cleanly')
   append('child-exits.tsv',name+'\t'+str(count))
   require(count==4,'expected four clean child exits')
 require(code==0,'exit '+str(code))
 return text
def build(pkg,name,*flags):
 b=work/(name+'.test')
 record('build-'+name,['go','test','-mod=readonly','-c',*flags,'-o',b,'./internal/'+pkg],secs=600)
 bins[b]=sha(b)
 append('binaries.tsv',stamp()+'\t'+b.name+'\t'+bins[b])
 return b
def test(name,b,top,full=False,cover=False):
 required=list(top)
 for t in top:required += [t+'/'+sub for sub in plan['required_subtests'].get(t,[])]
 cmd=[b,'-test.v','-test.failfast','-test.count=1','-test.timeout=300s']
 if not full:cmd+=['-test.run','^('+'|'.join(top)+')$']
 profile=v/(name+'.out')
 if cover:cmd+=['-test.coverprofile='+str(profile)]
 text=record(name,cmd,required,secs=330)
 if cover:require(profile.stat().st_size>10 and 'coverage:' in text,'coverage missing')
def main():
 append('environment.txt',json.dumps({k:x for k,x in env.items() if k not in ('PATH','HOME','USER')}))
 record('identity',[sys.executable,'-B',v/'integrity.py'])
 record('os',['sw_vers']);record('kernel',['uname','-smr'])
 dev=record('filesystem',['df','-P',work]).splitlines()[-1].split()[0]
 mount=[l for l in sp.check_output(['mount'],text=True).splitlines() if l.startswith(dev+' on ')]
 append('environment.txt',str(mount))
 require(mount,'filesystem unresolved')
 record('go-version',['go','version'])
 record('go-env',['go','env','GOOS','GOARCH','CGO_ENABLED','GOVERSION','CC','GOPROXY','GOTOOLCHAIN'])
 record('go-mod-verify',['go','mod','verify'])
 record('module-list',['go','list','-m','-json','all'])
 record('module-graph',['go','mod','graph'])
 record('dependencies',['go','list','-deps','-test','-f','{{.ImportPath}} {{join .Imports " "}}',*pkgs])
 record('packages',['go','list','-test','-json',*pkgs])
 record('whitespace',['git','diff','--check'])
 require(not record('format',['gofmt','-d',*sp.check_output(['git','diff','--name-only','HEAD'],text=True).splitlines()]),'format diff')
 b=build('storage','focused')
 names=plan['synchronized']
 test('observers',b,['TestOpenObserversDoNotCreateOrMutate'])
 for k,t in enumerate(names):test('focused-'+str(k+1),b,[t])
 test('q01',b,['TestOwnershipIdentity'])
 for j in range(1,6):
  for k,t in enumerate(names):test('repeat-%d-%d'%(j,k+1),b,[t])
 for pkg,top in plan['independent'].items():
  test('independent-'+pkg,build(pkg,'independent-'+pkg,'-overlay='+str(v/'independent-overlay.json')),top)
 for race in [False,True]:
  for pkg,top in plan['full'].items():
   n=('race-' if race else 'full-')+pkg
   test(n,build(pkg,n,*(['-race','-cover'] if race else [])),top,True,race)
 record('vet',['go','vet',*pkgs])
status=1
try:
 main()
 status=0
except BaseException as ex:
 append('STOP.txt',stamp()+' '+step+' '+str(ex))
 traceback.print_exc()
finally:
 check=sp.run(['pgrep','-f','^'+re.escape(str(work))+'/[^ ]+[.]test( |$)'],capture_output=True,text=True)
 left=list((work/'fixtures').iterdir())
 append('cleanup.txt',f'{stamp()} pgrep_rc={check.returncode} matches={check.stdout!r} errors={check.stderr!r} fixtures={left}')
 if check.returncode==1:
  shutil.rmtree(work)
  append('cleanup.txt','scratch_removed='+str(not work.exists()))
 if check.returncode!=1 or left or work.exists():
  append('STOP.txt','cleanup incomplete');status=1
 append('cleanup.txt','runner_exit='+str(status))
sys.exit(status)
