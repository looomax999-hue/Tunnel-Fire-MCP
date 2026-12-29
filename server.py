"""Tunnel simulation MCPs, local stdio. Only use trusted standalone models."""
import csv, json, math, os, re, shutil, site, subprocess, sys, tempfile, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from settings import CASES,INT,F,P,D
from mcp.server.fastmcp import FastMCP
import jobs,models,fields,native
hub=FastMCP('tunnel-fire-mcp')
hub.tool(name='cancel_job')(jobs.cancel)
@hub.tool()
def tunnel_ping()->dict:
    """Inspect local solver paths and runtime, without opening a GUI."""
    return dict(version='1.0.0',cases=str(CASES),fds=fds_ping(),pyrosim=pyrosim_ping(),pathfinder=pathfinder_ping(),validator=(INT/'fds-input-generator/scripts/validate_fds_input.py').exists())
def file(name,ext):
    p=(CASES/name).resolve()
    if not p.is_relative_to(CASES) or ':' in str(p.relative_to(CASES)) or p.suffix.lower()!=ext or not p.is_file():
        raise ValueError('Expected existing '+ext+' under '+str(CASES))
    return p

def call(cmd):
    r=subprocess.run(cmd,cwd=CASES,stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    return dict(code=r.returncode,text=(r.stdout+r.stderr).decode('utf8','replace')[-3500:])

@hub.tool()
def fds_ping()->dict:
    """Check local FDS OpenMP runtime."""
    return call([F,'-v'])

@hub.tool()
def fds_validate(model:str)->dict:
    """Static skill check of a standalone .fds under cases. Not solver validation."""
    return call([sys.executable,INT/'fds-input-generator/scripts/validate_fds_input.py',file(model,'.fds')])

def inspect(p):
    s=p.read_text(encoding='utf-8-sig',errors='replace')
    m=re.search(r"""(?i)\bCHID\s*=\s*['"]([A-Za-z0-9_-]+)['"]""",s)
    if not m: raise ValueError('Simple alphanumeric CHID required')
    return dict(chid=m[1],records={n:len(re.findall(r'(?im)^\s*&'+n+r'\b',s)) for n in ('HEAD','MESH','TIME','OBST','VENT','DEVC','TAIL')})

@hub.tool()
def pyrosim_inspect_export(model:str)->dict:
    """Summarize a PyroSim FDS export, approximate record counts."""
    return inspect(file(model,'.fds'))

@hub.tool()
def pyrosim_variant(model:str,seconds:float)->dict:
    """Copy an exported standalone FDS case and change T_END only. Preserve source."""
    p=file(model,'.fds')
    if not 0<seconds<=86400: raise ValueError('Time out of range')
    s=p.read_text(encoding='utf-8-sig')
    pattern=r'(?im)(^\s*&TIME\b[^/!]*?\bT_END\s*=\s*)[0-9.eEdD+-]+(?=[,\s/])'
    s,n=re.subn(pattern,lambda m:m[1]+str(seconds),s)
    if n!=1: raise ValueError('Expected a single explicit TIME/T_END')
    dest=Path(tempfile.mkdtemp(prefix='variant_',dir=CASES))/p.name
    dest.write_text(s,encoding='utf8')
    return dict(model=str(dest.relative_to(CASES)),**inspect(dest))

def launch(exe,p):
    return dict(pid=subprocess.Popen([exe,p],cwd=p.parent,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).pid)

@hub.tool()
def pyrosim_open(project:str)->dict:
    """Launch desktop PyroSim with an existing trusted .psm. PID only."""
    return launch(P,file(project,'.psm'))

@hub.tool()
def pathfinder_open(project:str)->dict:
    """Launch Pathfinder with an existing trusted .pth. PID only."""
    return launch(D/'pathfinder.exe',file(project,'.pth'))

@hub.tool()
def pyrosim_ping()->dict:
    """Check application and bundled solver files, not license."""
    return dict(app=P.is_file(),bundled_fds=(P.parent/'fds/fds.exe').is_file(),cases=str(CASES))

@hub.tool()
def pathfinder_ping()->dict:
    """Probe vendor runtime and CLI inputs, not license."""
    return dict(java=call([D/'jre/bin/java.exe','-version']),jar=(D/'pathfinder.jar').is_file(),testsim=(D/'testsim.bat').is_file(),cases=str(CASES))

def submit(p,cmd,kind):
    wd=Path(tempfile.mkdtemp(prefix=kind+'_',dir=CASES))
    shutil.copyfile(p,wd/p.name)
    (wd/'console.log').touch()
    jobs.start(wd,[(wd,[*cmd,p.name])])
    return dict(job=wd.name)
@hub.tool()
def fds_run(model:str)->dict:
    """Start one trusted standalone .fds in a new directory, one thread."""
    p=file(model,'.fds')
    inspect(p)
    return submit(p,[F],'fds')

@hub.tool()
def pathfinder_run(model:str)->dict:
    """Run a trusted vendor-exported simulator TXT via TestSim, not a PTH."""
    p=file(model,'.txt')
    lib=';'.join(str(D/x) for x in ('.','lib','lib/rlm','lib/vtk-6.3.0'))
    return submit(p,[D/'jre/bin/java.exe','-cp',D/'pathfinder.jar','-Djava.library.path='+lib,'inferno.TestSim'],'pf')

@hub.tool()
def job_status(job:str)->dict:
    """Read run log and files. Keep server alive for exit code collection."""
    if not re.fullmatch(r'(fds|pf)_[a-z0-9_]+',job): raise ValueError('Invalid job')
    p=file(job+'/console.log','.log')
    with p.open('rb') as f:
        f.seek(max(0,p.stat().st_size-2400))
        tail=f.read().decode('utf8','replace')
    c=p.parent/'exit.code'
    return dict(state=json.loads((p.parent/'state.json').read_text()) if (p.parent/'state.json').exists() else {},exit_code=int(c.read_text()) if c.exists() else None,tail=tail,files=[x.name for x in p.parent.iterdir()][:100])

@hub.tool()
def csv_summary(result:str,column:str='',header_row:int=1)->dict:
    """Read CSV columns and numeric stats. Header row is 1-based, 2 for FDS DEVC."""
    with file(result,'.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f)
        if not 1<=header_row<=20: raise ValueError('Invalid header row')
        for _ in range(header_row-1): next(reader)
        names=[x.strip() for x in next(reader)]
        if not column:return dict(columns=names[:200])
        if names.count(column)!=1:raise ValueError('Need one matching column')
        i=names.index(column)
        lo=math.inf
        hi=-lo
        count=skip=0
        for row in reader:
            try:v=float(row[i])
            except (IndexError,ValueError):skip+=1;continue
            if not math.isfinite(v):skip+=1;continue
            lo=min(lo,v);hi=max(hi,v);last=v;count+=1
        if not count:raise ValueError('No numeric data')
        return dict(count=count,skipped=skip,min=lo,max=hi,last=last)

@hub.tool()
def fds_results(job:str)->dict:
    """Inspect completed FDS Smokeview output with FDSReader."""
    import fdsreader
    if job_status(job)['exit_code']!=0:raise ValueError('Check job status')
    folder=CASES/job
    smv,=folder.glob('*.smv')
    sim=fdsreader.Simulation(str(file(str(smv),'.smv')))
    return dict(chid=sim.chid,meshes=len(sim.meshes),devices=len(sim.devices))

@hub.tool()
def pathfinder_clearance(result:str,time_column:str,remaining_column:str)->dict:
    """First recorded zero for a nonincreasing remaining-count CSV. Time uses source units."""
    with file(result,'.csv').open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if time_column==remaining_column or any((reader.fieldnames or []).count(c)!=1 for c in (time_column,remaining_column)):
            raise ValueError('Select distinct unique columns')
        last=-math.inf
        previous=math.inf
        zero=None
        initial=None
        for row in reader:
            t,n=float(row[time_column]),float(row[remaining_column])
            if not math.isfinite(t) or t<=last or not n.is_integer() or n<0 or n>previous:
                raise ValueError('Expected increasing time and nonincreasing integer counts')
            if initial is None:initial=int(n)
            if n==0 and zero is None:zero=t
            last,previous=t,n
        if not initial:raise ValueError('Initial occupancy must be positive')
        return dict(initial=initial,remaining=int(previous),last_time=last,first_zero_time=zero)


models.install(hub,CASES,file,D,F)
fields.install(hub,CASES,file,D)
native.install(hub,CASES,file,D)
if __name__=='__main__':
    hub.run(transport='stdio')
