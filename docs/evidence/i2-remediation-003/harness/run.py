import os,sys,subprocess as sp,tempfile,select,signal,hashlib
from pathlib import Path as P
w=P(__file__).resolve().parents[1]
procs=[]
def read(p):
 assert select.select([p.stdout],[],[],15)[0],"timeout"
 s=p.stdout.readline().decode().strip()
 print(p.pid,s)
 return s
def command(p,c):
 p.stdin.write((c+'\n').encode())
 return read(p)
def done(p):
 out,_=p.communicate(timeout=10)
 print(p.pid,'exit',p.returncode,out.decode().strip())
 assert p.returncode==0
def close(p):
 assert command(p,'close')=='RELEASED'
 done(p)
def start(mode,tmp,path):
 env=dict(os.environ,TMPDIR=str(root/tmp),QPATH=path,QMODE=mode)
 p=sp.Popen([str(w/'q01.test'),'-test.run=^TestQ01Process$','-test.timeout=90s'],cwd=root,env=env,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,bufsize=0)
 procs.append(p)
 print('START',p.pid,mode,tmp,path if not os.path.isabs(path) else 'absolute')
 s=read(p)
 if s=='DENIED ErrControllerOwned':
  done(p)
  return None
 assert s.startswith('ACTIVE '),s
 p.first=s
 return p
def snapshot():
 return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [db,P(str(db)+'-wal')] if p.exists()}
def contest(a,mode,tmp,path,label):
 assert os.path.samefile(root/path,db)
 prior=snapshot()
 print('CASE',label,'same_inode',db.stat().st_dev,db.stat().st_ino, 'prior',prior)
 assert command(a,'status')==a.first
 b=start(mode,tmp,path)
 if b:
  # Establish overlap before releasing either process. No second write or recovery.
  assert command(a,'status')==a.first
  assert command(b,'status')==b.first
  assert a.poll() is None and b.poll() is None
  print('FAIL simultaneous ownership',label,'main_and_wal_equal',prior==snapshot())
  for lock in sorted(root.glob('*/drydock-locks-*/*.lock')):
   print('lock root',lock.relative_to(root).parts[0],'lock inode',lock.stat().st_ino)
  sys.exit(1)
 assert command(a,'status')==a.first
 assert snapshot()==prior
 print('PASS',label)
with tempfile.TemporaryDirectory(prefix='q01-state-',dir=w) as tmp:
 root=P(tmp)
 try:
  for name in ['shared','distinct']:
   (root/name).mkdir(mode=0o700)
   with tempfile.TemporaryFile(dir=root/name) as f:f.write(b'control')
  db=root/'ledger.db'
  a=start('seed','shared',str(db))
  (root/'sym').symlink_to(db)
  os.link(db,root/'hard')
  paths=[('absolute',str(db)),('relative','ledger.db'),('symlink','sym'),('hardlink','hard')]
  for label,path in paths:contest(a,'alias','shared',path,'shared-lease-'+label)
  contest(a,'store','shared',str(db),'shared-OpenOwned')
  close(a)
  a=start('store','shared',str(db))
  assert a
  print('PASS clean reacquisition')
  a.kill()
  assert a.wait(timeout=10)==-signal.SIGKILL
  print('controlled SIGKILL reaped',a.pid)
  a=start('store','shared',str(db))
  assert a
  print('PASS post-termination reacquisition')
  contest(a,'store','shared',str(db),'post-kill-shared-OpenOwned')
  for label,path in paths:contest(a,'store' if label=='absolute' else 'alias','distinct',path,'distinct-'+label)
  print('PASS Q01 local')
 finally:
  for p in reversed(procs):
   if p.poll() is None:
    try:close(p)
    except Exception:
     if p.poll() is None:p.kill()
     p.wait(timeout=10)
     print('forced cleanup',p.pid)
  print('CLEANUP children',[(p.pid,p.poll()) for p in procs])
