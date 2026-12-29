from settings import P
"""Single-mesh FDS volume sampling and Thunderhead exchange."""
import csv, itertools, math, re, tempfile, subprocess
from pathlib import Path

def weights(axes,point):
    import numpy as np
    intervals=[]
    for axis,v in zip(axes,point,strict=True):
        if not math.isfinite(v) or not axis[0]<=v<=axis[-1]:
            return []
        i=min(max(1,int(np.searchsorted(axis,v))),len(axis)-1)
        f=(v-float(axis[i-1]))/(float(axis[i])-float(axis[i-1]))
        intervals.append(((i-1,1-f),(i,f)))
    return [(tuple(k for k,w in cell),math.prod(w for k,w in cell))
            for cell in itertools.product(*intervals) if all(w>0 for k,w in cell)]

def install(hub,C,file,D):
    def new(prefix):return Path(tempfile.mkdtemp(prefix=prefix+'_',dir=C))
    def rel(p):return p.relative_to(C).as_posix()

    @hub.tool()
    def volume_case(model:str,max_dt_s:float,output_interval_s:float)->dict:
        """Copy one unmodified V2 fire template. Limit initial/max step; replace 2D slice by 3 node-based volumes."""
        src=file(model,'.fds')
        s=src.read_text(encoding='utf-8-sig')
        mesh=re.findall(r'(?m)^&MESH IJK=(\d+),(\d+),(\d+), XB=(0,\d+,0,\d+,0,\d+) /$',s)
        tm=re.findall(r'(?m)^&TIME T_END=([0-9.eE+-]+) /$',s)
        plane="&SLCF PBZ=1.75, QUANTITY='TEMPERATURE' /"
        if len(mesh)!=1 or len(tm)!=1 or s.count(plane)!=1 or s.count('&SLCF')!=1 or s.count('&DUMP NFRAMES=100 /')!=1 or "ID='FIRE'" not in s:
            raise ValueError('Use a standalone V2 fire template')
        end=float(tm[0])
        if not 0<max_dt_s<=output_interval_s<=end<=86400 or end/max_dt_s>1e6:
            raise ValueError('Invalid interval or too many time steps')
        n=math.prod(int(v)+1 for v in mesh[0][:3])*(math.ceil(end/output_interval_s)+2)*12
        if n>250_000_000:raise ValueError('Estimated volume data exceeds 250 MB')
        s=s.replace('&TIME T_END=',f'&TIME DT={max_dt_s}, RESTRICT_TIME_STEP=.TRUE., T_END=')
        s=s.replace('&DUMP NFRAMES=100 /',f'&DUMP NFRAMES=100, DT_SL3D={output_interval_s} /')
        s=s.replace(plane,'\n'.join(f"&SLCF XB={mesh[0][3]}, QUANTITY={q} /" for q in
            ["'TEMPERATURE'","'VISIBILITY'","'VOLUME FRACTION', SPEC_ID='CARBON MONOXIDE'"]))
        p=new('volume')/src.name
        p.write_text(s,encoding='utf8')
        return dict(model=rel(p),estimate_bytes=n)

    @hub.tool()
    def trajectory_import(source:str,columns:list[str],seconds_per_unit:float=1,
                          metres_per_unit:float=1,offset_s:float=0,offset_xyz:list[float]|None=None)->dict:
        """Map a long-form CSV to id,time,x,y,z. Supply five source column names in that order. No rotation."""
        off=[0,0,0] if offset_xyz is None else offset_xyz
        if len(off)!=3 or len(columns)!=5 or len(set(columns))!=5 or min(seconds_per_unit,metres_per_unit)<=0:
            raise ValueError('Check offset, units and column names')
        path=new('tracks')/'track.csv'
        last={};n=0
        with file(source,'.csv').open(encoding='utf-8-sig',newline='') as src,path.open('w',encoding='utf8',newline='') as dst:
            reader=csv.DictReader(src)
            if any((reader.fieldnames or []).count(k)!=1 for k in columns):raise ValueError('Missing or duplicate columns')
            out=csv.writer(dst);out.writerow(['id','time','x','y','z'])
            for row in reader:
                who=row[columns[0]].strip()
                t=float(row[columns[1]])*seconds_per_unit+offset_s
                xyz=[float(row[k])*metres_per_unit+b for k,b in zip(columns[2:],off)]
                if not who or not all(map(math.isfinite,[t,*xyz])) or t<=last.get(who,-math.inf):
                    raise ValueError('Invalid or non-increasing per-person trajectory')
                last[who]=t;n+=1
                out.writerow([who,t,*xyz])
        if not n:raise ValueError('Empty track')
        return dict(trajectory=rel(path),occupants=len(last),rows=n)

    @hub.tool()
    def volume_match(smv:str,trajectory:str)->dict:
        """Sample trusted completed single-mesh FDS node volumes in time and XYZ. No extrapolation. Check paths avoid solids."""
        import fdsreader,numpy as np
        p=file(smv,'.smv')
        if sum(x.stat().st_size for x in p.parent.glob('*.sf'))>300_000_000:raise ValueError('Volume files too large')
        sim=fdsreader.Simulation(str(p))
        if len(sim.meshes)!=1:raise ValueError('Single mesh only')
        arrays=[];axes=None
        for name,unit in [('TEMPERATURE','C'),('SOOT VISIBILITY','m'),('CARBON MONOXIDE VOLUME FRACTION','mol/mol')]:
            sl,=[x for x in sim.slices if x.quantity.name==name and x.quantity.unit==unit and not x.cell_centered and x.orientation==0]
            coords=sl.get_coordinates()
            current=[np.asarray(a,dtype=float) for a in [sl.times,*[coords[k] for k in 'xyz']]]
            if any(len(a)<2 or not np.all(np.diff(a)>0) for a in current):raise ValueError('Invalid axes')
            if axes is not None and any(not np.array_equal(a,b) for a,b in zip(axes,current)):raise ValueError('Inconsistent field axes')
            axes=current
            data=sl.to_global()
            if data.shape!=tuple(map(len,axes)):raise ValueError('Unexpected array order')
            arrays.append(data)
        path=new('sampled')/'exposure.csv'
        ok=bad=0
        with file(trajectory,'.csv').open(encoding='utf-8-sig') as src,path.open('w',encoding='utf8',newline='') as dst:
            out=csv.writer(dst);out.writerow(['id','time','x','y','z','status','T_C','VIS_m','CO_ppm'])
            for r in csv.DictReader(src):
                pt=[float(r[k]) for k in ('time','x','y','z')]
                w=weights(axes,pt)
                vals=[sum(float(a[idx])*v for idx,v in w) for a in arrays]
                vals[2]*=1e6
                status='ok'
                if not w:status='outside_time' if not axes[0][0]<=pt[0]<=axes[0][-1] else 'outside_space'
                elif not all(map(math.isfinite,vals)):status='invalid_field'
                if status=='ok':ok+=1
                else:bad+=1;vals=['']*3
                out.writerow([r['id'],*pt,status,*vals])
        return dict(output=rel(path),matched=ok,unmatched=bad,frames=len(axes[0]),end_s=float(axes[0][-1]))

    def results(app,source,ext,launch):
        exe=(D if app=='Pathfinder' else P.parent)/(app+'Results.exe')
        p=file(source,ext)
        if not exe.is_file():raise FileNotFoundError(exe)
        info=dict(executable=str(exe),input=rel(p),launched=False)
        if launch:
            proc=subprocess.Popen([exe,p],cwd=p.parent,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            info.update(launched=True,pid=proc.pid)
        return info
    @hub.tool()
    def pyrosim_results(smv:str,launch:bool=False)->dict:
        """Preflight local SMV path. Explicit launch opens PyroSim Results; PID does not confirm license."""
        return results('PyroSim',smv,'.smv',launch)
    @hub.tool()
    def pathfinder_results(pfr:str,launch:bool=False)->dict:
        """Preflight PFR path. Explicit launch opens Pathfinder Results."""
        return results('Pathfinder',pfr,'.pfr',launch)

