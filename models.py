"""Version 2 tools. Only trusted local standalone simulation files."""
import csv,math,tempfile,subprocess,shutil,json,bisect,itertools,sys,os
from pathlib import Path

def install(hub,C,file,D,F):
    def folder(prefix):
        return Path(tempfile.mkdtemp(prefix=prefix+'_',dir=C))
    def rel(p):return p.relative_to(C).as_posix()
    @hub.tool()
    def tunnel_cases(length_m:int,width_m:int,height_m:int,cell_m:float,end_s:float,
                     fire_kw:list[float],wind_ms:list[float],rise_s:float=1.0)->dict:
        """Generate rectangular standalone FDS cases importable into PyroSim. One idealized 2x1x1 m burner vehicle, +X inlet. Research template only."""
        if not (8<=length_m<=5000 and 4<=width_m<=40 and 3<=height_m<=20
                and cell_m in (.1,.2,.25,.5) and 0<rise_s<=end_s<=86400
                and 1<=len(fire_kw)*len(wind_ms)<=24
                and all(0<=h<=200000 for h in fire_kw) and all(0<=v<=30 for v in wind_ms)):
            raise ValueError('Invalid geometry, grid, times, HRR, wind or batch size')
        L,W,H=length_m,width_m,height_m
        ijk=[round(d/cell_m) for d in (L,W,H)]
        if math.prod(ijk)>5000000:raise ValueError('Template limited to 5 million cells')
        x,y=L//2,W//2
        root=folder('tunnel')
        rows=[]
        for i,(h,v) in enumerate(itertools.product(fire_kw,wind_ms)):
            cid=f'tunnel{i:02d}'
            lines=[f"&HEAD CHID='{cid}' /",f"&MESH IJK={','.join(map(str,ijk))}, XB=0,{L},0,{W},0,{H} /",
                   f"&TIME T_END={end_s} /","&DUMP NFRAMES=100 /"]
            if h:
                lines.extend(["&REAC FUEL='PROPANE', SOOT_YIELD=0.05, CO_YIELD=0.01 /",
                    f"&SURF ID='FIRE', HRRPUA={h/2}, RAMP_Q='growth' /",
                    "&RAMP ID='growth', T=0, F=0 /",f"&RAMP ID='growth', T={rise_s}, F=1 /"])
            top='FIRE' if h else 'INERT'
            lines.append(f"&OBST XB={x-1},{x+1},{y-1},{y},0,1, SURF_IDS='{top}','INERT','INERT' /")
            if v:lines.append(f"&SURF ID='INLET', VEL={-v} /")
            inlet='INLET' if v else 'OPEN'
            lines.extend([f"&VENT MB='XMIN', SURF_ID='{inlet}' /","&VENT MB='XMAX', SURF_ID='OPEN' /"])
            stations=[]
            for j,pos in enumerate((L/4,L/2,3*L/4)):
                xyz=[pos,W/2,1.75]
                stations.append(xyz)
                for prefix,q in [('T','TEMPERATURE'),('VIS','VISIBILITY'),('CO','VOLUME FRACTION')]:
                    spec=", SPEC_ID='CARBON MONOXIDE'" if prefix=='CO' else ''
                    if not h and prefix!='T':continue
                    lines.append(f"&DEVC ID='{prefix}{j}', XYZ={','.join(map(str,xyz))}, QUANTITY='{q}'{spec} /")
            lines+=["&SLCF PBZ=1.75, QUANTITY='TEMPERATURE' /","&TAIL /"]
            p=root/(cid+'.fds')
            p.write_text('\n'.join(lines)+'\n',encoding='ascii')
            rows.append(dict(model=rel(p),target_kw=h,rise_s=rise_s,end_s=end_s,wind_ms=v,stations=stations))
        (root/'manifest.json').write_text(json.dumps(rows,indent=2))
        return dict(manifest=rel(root/'manifest.json'),cases=rows,cells=math.prod(ijk))

    @hub.tool()
    def hrr_audit(result:str,target_kw:float,rise_s:float)->dict:
        """Compare HRR CSV to linear-ramp nominal burner. Trapezoid estimate, not validation."""
        if not (0<target_kw<math.inf and 0<rise_s<math.inf):raise ValueError('Positive finite inputs required')
        with file(result,'.csv').open(encoding='utf-8-sig') as f:
            rows=csv.reader(f)
            if [x.strip() for x in next(rows)[:2]]!=['s','kW'] or [x.strip() for x in next(rows)[:2]]!=['Time','HRR']:raise ValueError('Need FDS HRR in kW')
            vals=[(float(r[0]),float(r[1])) for r in rows]
        if len(vals)<2 or vals[0][0]!=0 or not all(math.isfinite(t) and math.isfinite(q) for t,q in vals):raise ValueError('Expected finite series starting at zero')
        energy=0
        for (a,x),(b,y) in itertools.pairwise(vals):
            if b<=a:raise ValueError('Non-increasing time')
            energy+=(b-a)*(x+y)/2
        t,q=max(vals,key=lambda p:p[1])
        end=vals[-1][0]
        nominal=target_kw*(end-rise_s/2 if end>=rise_s else end**2/(2*rise_s))
        return dict(peak_kw=q,peak_s=t,peak_ratio=q/target_kw,approx_kj=energy,nominal_kj=nominal,energy_ratio=energy/nominal,end_s=end)


    def java():
        lib=';'.join(str(D/x) for x in ('.','lib','lib/rlm','lib/vtk-6.3.0'))
        return [D/'jre/bin/java.exe','-cp',D/'pathfinder.jar','-Djava.library.path='+lib]
    @hub.tool()
    def pathfinder_variants(project:str,count:int,seed:int=42)->dict:
        """Use vendor Monte Carlo on a new PTH copy. Legacy PTH may require GUI re-save."""
        if not 1<=count<=20:raise ValueError('count 1..20')
        wd=folder('variants')
        shutil.copyfile(file(project,'.pth'),wd/'input.pth')
        cmd=java()
        cmd[2]=str(Path(__file__).resolve().parent)+';'+str(cmd[2])
        cmd+=['MonteBridge','--install-folder='+str(D),'--rseed='+str(seed),'input.pth',str(count)]
        with (wd/'run.log').open('wb') as log:
            r=subprocess.run(cmd,cwd=wd,stdin=subprocess.DEVNULL,stdout=log,stderr=log,env=dict(os.environ,APPDATA=str(wd/'prefs')),timeout=90)
        paths=[rel(p) for p in wd.rglob('*') if p.is_file() and p.parent.name=='input_variations']
        return dict(code=r.returncode,outputs=paths[:100],log=rel(wd/'run.log'))

    def batch(models,kind):
        if not 1<=len(models)<=24:raise ValueError('1..24 cases')
        src=[file(m,'.fds' if kind=='fds' else '.txt') for m in models]
        wd=folder('batch')

        jobs=[]
        for i,p in enumerate(src):
            dest=wd/str(i)
            dest.mkdir()
            name='input'+p.suffix
            shutil.copyfile(p,dest/name)
            jobs.append(dict(source=rel(p),dir=str(i)))
        (wd/'jobs.json').write_text(json.dumps(jobs))
        from jobs import start
        cmd=[F,'input.fds'] if kind=='fds' else java()+['inferno.TestSim','input.txt']
        start(wd,[(wd/str(i),cmd) for i in range(len(src))])
        return dict(batch=wd.name)
    @hub.tool()
    def fds_batch(models:list[str])->dict:
        """Run 1..24 independent trusted FDS inputs sequentially. One OpenMP thread."""
        return batch(models,'fds')
    @hub.tool()
    def pathfinder_batch(models:list[str])->dict:
        """Run independent standalone Pathfinder simulator TXT exports sequentially."""
        return batch(models,'pf')
    @hub.tool()
    def batch_status(batch:str)->dict:
        """Return each exit code, log and output names for a batch."""
        wd=file(batch+'/jobs.json','.json').parent
        items=[]
        for i,j in enumerate(json.loads((wd/'jobs.json').read_text())):
            d=wd/str(i)
            status=d/'state.json'
            items.append(dict(source=j['source'],folder=rel(d),state=json.loads(status.read_text()) if status.exists() else {'status':'queued'},
                              files=[x.name for x in d.iterdir()][:50]))
        return dict(items=items)

    @hub.tool()
    def exposure_match(manifest:str,model:str,devices:str,trajectory:str,max_distance_m:float)->dict:
        """Match template DEVC to UTF8 CSV id,time,x,y,z in shared SI coordinates. Nearest station, linear time. Never extrapolate."""
        if not 0<max_distance_m<math.inf:raise ValueError('Set a finite positive radius')
        row,=[r for r in json.loads(file(manifest,'.json').read_text()) if r['model']==model]
        dev=file(devices,'.csv')
        src=file(model,'.fds')
        if dev.name!=src.stem+'_devc.csv' or not any(p.read_bytes()==src.read_bytes() for p in dev.parent.glob('*.fds')):raise ValueError('Device source and template do not match')
        pts=row['stations']
        if len(pts)!=3 or any(len(p)!=3 for p in pts):raise ValueError('Expected three stations')
        cols=['T','VIS','CO'] if row['target_kw'] else ['T']
        times=[];data=[]
        with file(devices,'.csv').open(encoding='utf-8-sig') as f:
            reader=csv.reader(f)
            units=next(reader)
            names=[s.strip() for s in next(reader)]
            indices=[names.index(k) for k in ['Time']+[c+str(i) for i in range(3) for c in cols]]
            for r in reader:
                t,*vals=[float(r[i]) for i in indices]
                if not all(map(math.isfinite,[t]+vals)) or times and t<=times[-1]:raise ValueError('Invalid time series')
                times.append(t);data.append(vals)
        if len(times)<2:raise ValueError('Need at least two samples')
        path=folder('exposure')/'matched.csv'
        n=miss=0
        with file(trajectory,'.csv').open(encoding='utf-8-sig') as src,path.open('w',newline='') as out:
            writer=csv.writer(out)
            writer.writerow(['id','time','x','y','z','station','distance_m','status']+[c+'_'+units[indices[i+1]].strip() for i,c in enumerate(cols)])
            for r in csv.DictReader(src):
                t,x,y,z=[float(r[k]) for k in ('time','x','y','z')]
                if not all(map(math.isfinite,[t,x,y,z])):raise ValueError('Invalid trajectory')
                dist,i=min((math.dist((x,y,z),p),i) for i,p in enumerate(pts))
                state='outside_time' if not times[0]<=t<=times[-1] else 'outside_radius' if dist>max_distance_m else 'ok'
                vals=['']*len(cols)
                if state=='ok':
                    j=max(1,bisect.bisect_left(times,t))
                    a=(t-times[j-1])/(times[j]-times[j-1])
                    vals=[(1-a)*data[j-1][k]+a*data[j][k] for k in range(i*len(cols),(i+1)*len(cols))]
                else:miss+=1
                writer.writerow([r['id'],t,x,y,z,i,dist,state]+vals);n+=1
        return dict(output=rel(path),matched=n-miss,unmatched=miss)

