import sys,hashlib,zipfile
from pathlib import PurePosixPath
with zipfile.ZipFile(sys.argv[1]) as z:
 names=z.namelist()
 assert len(names)==1682 and len(set(names))==len(names)
 assert not any(PurePosixPath(n).is_absolute() or '..' in PurePosixPath(n).parts or '\\' in n or z.getinfo(n).external_attr>>28==10 for n in names)
 manifest=[s.split('  ',1) for s in z.read('SHA256SUMS').decode().splitlines()]
 assert len(manifest)==1681 and {n for _,n in manifest}==set(names)-{'SHA256SUMS'}
 for h,n in manifest:assert hashlib.sha256(z.read(n)).hexdigest()==h,n
 print('Verified all 1681 files')
