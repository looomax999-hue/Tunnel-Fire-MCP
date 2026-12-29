import os,sys,json,shutil,subprocess,venv,importlib.metadata as meta
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
conf=root/'config.json'
cfg=json.loads(conf.read_text(encoding='utf-8-sig')) if conf.exists() else {}
def locate(key,choices,check):
    for p in ([Path(cfg[key])] if cfg.get(key) else choices):
        if (p/check).is_file():return p.resolve()
    raise SystemExit('Set '+key+' in config.json; missing '+check)
apps=[Path(os.environ.get('TUNNEL_APPS','G:/Simulation/Apps')),Path(sys.base_prefix).parent,Path(os.environ['ProgramFiles'])]
integrations=Path(cfg.get('integrations',apps[0].parent/'Integrations')).resolve()
for k,sub,check in [('fds','FDS/FDS6/bin','fds_openmp.exe'),('pyrosim','PyroSim','pyrosim.jar'),('pathfinder','Pathfinder','pathfinder.jar')]:
    dirs=[a/sub for a in apps]
    if k=='fds' and shutil.which('fds_openmp'):dirs.append(Path(shutil.which('fds_openmp')).parent)
    if k!='fds':dirs.extend(Path(os.environ['ProgramFiles']).glob(sub+' 2024*'))
    cfg[k]=str(locate(k,dirs,check))
cfg['integrations']=str(integrations)
cfg.setdefault('cases','cases')
conf.write_text(json.dumps(cfg,indent=2),encoding='utf8')
cases=Path(cfg['cases'])
(cases/'pf_example').mkdir(exist_ok=True,parents=True)
def seed(src,dest):
    if not dest.exists():shutil.copyfile(src,dest)
for n in ['probe.fds','corridor4.fds','synthetic.csv']:seed(root/n,cases/n)
for n in ['cornering.pth','encounter.pth']:seed(Path(cfg['pathfinder'])/'examples'/n,cases/'pf_example'/n)
rt=root/'runtime'
rt.mkdir(exist_ok=True)
for name in ('fds_openmp.exe','libiomp5md.dll','mpi/impi.dll','mpi/libfabric.dll'):
    src=Path(cfg['fds'])/name
    dst=rt/src.name
    if not dst.exists() or dst.stat().st_mtime_ns!=src.stat().st_mtime_ns:shutil.copy2(src,dst)
env=root/'.venv'
python=env/'Scripts/python.exe'
if not python.exists():venv.create(env,with_pip=False)
if '--online' in sys.argv:
    subprocess.run([python,'-m','ensurepip'],check=True)
    subprocess.run([python,'-m','pip','install','-r','requirements.txt'],check=True)
else:
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    source=[integrations/'anaconda-mcp/.venv/Lib/site-packages',Path(sys.base_prefix)/'Lib/site-packages']
    dest=env/'Lib/site-packages'
    packages={}
    for base in source:
        for d in meta.distributions(path=[str(base)]):
            packages.setdefault(canonicalize_name(d.name),d)
    copied={}
    def take(req):
        r=Requirement(req)
        if r.marker and not r.marker.evaluate():return
        key=canonicalize_name(r.name)
        if key in copied:return
        d=packages[key]
        if not r.specifier.contains(d.version):raise ValueError(str(r)+' got '+d.version)
        copied[key]=d.version
        base=Path(d.locate_file('')).resolve()
        for entry in d.files or []:
            p=Path(d.locate_file(entry)).resolve()
            if not p.is_relative_to(base) or not p.is_file() or p.suffix=='.pyc':continue
            out=dest/p.relative_to(base)
            out.parent.mkdir(parents=True,exist_ok=True)
            if not out.exists() or out.stat().st_size!=p.stat().st_size:shutil.copy2(p,out)
        for dep in d.requires or []:take(dep)
    for req in Path('requirements.txt').read_text().splitlines():take(req)
    Path('installed.json').write_text(json.dumps(copied,indent=2))
subprocess.run([python,'-I','-c','from mcp.server.fastmcp import FastMCP; import numpy,fdsreader,pywintypes;print("SDK OK")'],check=True)
print('Ready:',root)
