import json,datetime,subprocess as sp,time,sys,shlex,os,hashlib
from pathlib import Path
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
os.umask(0o077)
cmd=['/usr/bin/ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','ConnectTimeout=8','-o','ConnectionAttempts=1','-o','ForwardAgent=no','-o','ClearAllForwardings=yes','-o','ControlMaster=no','-o','ControlPath=none','adam@192.168.50.99']
def save(n,x):
 with open(n,'x') as f:json.dump(x,f,indent=2)
for row in Path('procedure.sha256').read_text().splitlines():
 h,n=row.split('  ',1)
 if hashlib.sha256(Path(n).read_bytes()).hexdigest()!=h:raise SystemExit("procedure drift")
obs=Path('observations.txt').read_text()
start=time.monotonic()
save('launch.json',dict(start=stamp(),argv=cmd,remote_argv=['/usr/bin/python3','-I','-B','-c','<observations.txt contents>'],pid=os.getpid(),timeout=180))
with open('guest.jsonl','xb') as out,open('stderr.log','xb') as err:
 p=sp.Popen(cmd+['/usr/bin/python3 -I -B -c '+shlex.quote(obs)],stdout=out,stderr=err,stdin=sp.DEVNULL)
 try:rc=p.wait(timeout=180)
 except sp.TimeoutExpired:
  p.kill();p.wait();rc=124
save('exit.json',dict(exit=rc,pid=p.pid,end=stamp(),seconds=time.monotonic()-start))
print('exit',rc,Path('stderr.log').read_text()[-500:])
for line in Path('guest.jsonl').read_text().splitlines():
 print(line[:170])
sys.exit(rc)
