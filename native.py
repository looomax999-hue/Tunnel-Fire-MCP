from settings import P
"""Thunderhead 2024.2.1209 adapters. Only open trusted local simulations."""
import csv, math, os, re, shutil, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def install(hub,C,file,D):
    def new(prefix):return Path(tempfile.mkdtemp(prefix=prefix+'_',dir=C))
    def rel(p):return p.relative_to(C).as_posix()
    def run(app,wd,main,args,log):
        lib=';'.join(str(app/x) for x in ('.','lib','lib/rlm','lib/vtk-6.3.0'))
        cmd=[app/'jre/bin/java.exe','-cp',str(ROOT)+';'+str(app/(('pathfinder' if app==D else 'pyrosim')+'.jar')),'-Djava.library.path='+lib,main,*args]
        with (wd/log).open('wb') as out:
            r=subprocess.run(cmd,cwd=wd,env=dict(os.environ,APPDATA=str(wd/'prefs')),stdin=subprocess.DEVNULL,stdout=out,stderr=out,timeout=90)
        text=(wd/log).read_text(errors='replace')
        if r.returncode:raise ValueError(rel(wd/log)+' '+text[-600:])
        return text
    @hub.tool()
    def pyrosim_native(source:str,title:str,restrict_dt:bool=False)->dict:
        """Create a PSM from trusted standalone FDS or edit a trusted PSM copy, reload and export. Optional timestep repair creates a separate solver deck."""
        ext=Path(source).suffix.lower()
        if ext not in ('.psm','.fds') or not re.fullmatch(r'[\w .()-]{1,90}',title):raise ValueError('Check file type or title')
        wd=new('pyro4')
        src=file(source,ext)
        log=run(P.parent,wd,'PyroBridge',[str(src),'project',title],'export.log')
        deck=wd/'project.fds'
        s=deck.read_text(encoding='utf8')
        if 'ROUNDTRIP_OK' not in log or title not in s or '&MESH' not in s:raise ValueError(rel(wd/'export.log'))
        repaired=False
        target=deck
        if restrict_dt:
            time,=re.findall(r'&TIME\b[^/]*',s)
            if not re.search(r'\bDT\s*=',time) or 'LOCK_TIME_STEP' in time:raise ValueError('Expected explicit DT and no time lock')
            if 'RESTRICT_TIME_STEP' not in time:
                target=wd/'solver.fds'
                target.write_text(s.replace(time,time.rstrip()+', RESTRICT_TIME_STEP=.TRUE.'),encoding='utf8')
                repaired=True
            elif not re.search(r'RESTRICT_TIME_STEP\s*=\s*\.TRUE\.',time):raise ValueError('Check explicitly disabled restriction')
        return dict(project=rel(wd/'project.psm'),export=rel(deck),solver=rel(target),repaired=repaired,log=rel(wd/'export.log'))

    @hub.tool()
    def pathfinder_native(project:str,interval_s:float=.1)->dict:
        """Solve a trusted PTH, then replay its generated TXT with detailed CSV enabled. Small cases only, 90 seconds per run."""
        if not .025<=interval_s<=5:raise ValueError('CSV interval out of range')
        wd=new('native4')
        shutil.copyfile(file(project,'.pth'),wd/'case.pth')
        run(D,wd,'inferno.TestSim',['case.pth'],'native.log')
        orig=wd/'case'/'case.txt'
        if not orig.exists():raise ValueError('No solver TXT, see '+rel(wd/'native.log'))
        replay=wd/'detail'
        replay.mkdir()
        s=orig.read_text(encoding='utf-8-sig')
        for key,value in [('dt_csv_data',interval_s),('occ_csv_file_as_one',1)]:
            s,n=re.subn('(?m)^'+key+r'[ \t]+\S+',key+' '+str(value),s)
            if n!=1:raise ValueError(key)
        s,n=re.subn(r'("OccProfile.PRINT_EXTRA_OUTPUT"\s*:\s*)[01]',r'\g<1>1',s)
        if not n:raise ValueError('No individual output settings')
        (replay/'case.txt').write_text(s,encoding='utf8')
        run(D,replay,'inferno.TestSim',['case.txt'],'detail.log')
        def exits(d):
            with (d/'case_occupants.csv').open(encoding='utf-8-sig') as f:
                return {r['id']:float(r['exit time(s)']) for r in csv.DictReader(f)}
        a,b=exits(orig.parent),exits(replay)
        detail=replay/'case_occupants_detailed.csv'
        if not a or a.keys()!=b.keys() or not detail.exists():raise ValueError('Missing outputs: '+rel(wd))
        return dict(native=rel(orig),detailed=rel(detail),summary=rel(replay/'case_occupants.csv'),pfr=rel(replay/'case.pfr'),occupants=len(a),last_exit_s=max(b.values()),max_exit_delta_s=max(abs(a[k]-b[k]) for k in a))
    @hub.tool()
    def pathfinder_track(detailed:str,summary:str,height_m:float,delay_s:float)->dict:
        """Convert SI detailed CSV to breathing coordinates. Drop samples after exit. Same axes and origin required."""
        if not 0<height_m<=3 or not 0<=delay_s<math.inf:raise ValueError('Invalid height/delay')
        with file(summary,'.csv').open(encoding='utf-8-sig') as f:
            ends={r['id']:float(r['exit time(s)']) for r in csv.DictReader(f)}
        dst=new('tracks4')/'track.csv'
        last={};count=drop=0
        with file(detailed,'.csv').open(encoding='utf-8-sig') as src,dst.open('w',newline='') as out:
            rd=csv.DictReader(src)
            units=next(rd)
            if [units[k] for k in ('t','x','y','z')]!=['s','m','m','m']:raise ValueError('Expected SI units')
            w=csv.writer(out);w.writerow(['id','time','x','y','z'])
            for row in rd:
                who=row['id']
                t,x,y,z=[float(row[k]) for k in ('t','x','y','z')]
                if not all(map(math.isfinite,[t,x,y,z,ends[who]])) or t<=last.get(who,-math.inf):raise ValueError('Invalid track')
                if ends[who]>=0 and t>ends[who]:drop+=1;continue
                w.writerow([who,t+delay_s,x,y,z+height_m]);count+=1;last[who]=t
        if last.keys()!=ends.keys():raise ValueError('Missing tracks')
        return dict(trajectory=rel(dst),rows=count,removed_after_exit=drop,persons=len(last))
