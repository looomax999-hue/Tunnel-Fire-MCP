import asyncio,json,os,sys
from settings import ROOT,CASES
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    for app in ['pyrosim','fds','pathfinder']:
        opts=StdioServerParameters(command=sys.executable,args=['-I',str(ROOT/'server.py')],env=dict(os.environ))
        async with stdio_client(opts) as streams,ClientSession(*streams) as s:
            await s.initialize()
            print(app,[t.name for t in (await s.list_tools()).tools])
            async def run(name,**kw):
                r=await s.call_tool(name,kw)
                print(name,r.content[0].text[:350])
                assert not r.isError
                return json.loads(r.content[0].text)
            if app=='pyrosim':
                init=await run('tunnel_cases',length_m=12,width_m=4,height_m=3,cell_m=.25,end_s=8,fire_kw=[100],wind_ms=[0],rise_s=1)
                spec=await run('volume_case',model=init['cases'][0]['model'],max_dt_s=.05,output_interval_s=.4)

            if app=='fds':
                job=(await run('fds_run',model=spec['model']))['job']
                for _ in range(45):
                    await asyncio.sleep(1)
                    st=await run('job_status',job=job)
                    if st['exit_code'] is not None:break
                assert st['exit_code']==0 and 'completed successfully' in st['tail']
            if app=='pathfinder':
                await run('pyrosim_results',smv=job+'/tunnel00.smv')
                src=CASES/job/'test.csv'
                src.write_text('person,ms,X,Y,Z\nA,0,3000,2000,1750\nA,4130,6120,2030,1770\nA,8000,6000,2000,1750\nA,9000,6000,2000,1750\nB,4000,13000,1000,1800\n')
                tr=await run('trajectory_import',source=job+'/test.csv',columns=['person','ms','X','Y','Z'],seconds_per_unit=.001,metres_per_unit=.001)
                r=await run('volume_match',smv=job+'/tunnel00.smv',trajectory=tr['trajectory'])
                assert r['frames']==21 and r['matched']==3 and r['unmatched']==2
                import csv
                with (CASES/r['output']).open() as f:rows=list(csv.DictReader(f))
                assert abs(float(rows[0]['T_C'])-20)<.001
                assert [x['status'] for x in rows[-2:]]==['outside_time','outside_space']
    import numpy as np
    from fields import weights
    w=weights([np.array([0.,1.])]*4,[.1,.2,.3,.4])
    assert len(w)==16 and abs(sum(sum(i)*v for i,v in w)-1)<1e-12
    print('PASS')
asyncio.run(main())



