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
                first=await run('pyrosim_native',source='corridor4.fds',title='V4 corridor')
                edit=await run('pyrosim_native',source=first['project'],title='V4 revised corridor',restrict_dt=True)
                txt=(CASES/edit['solver']).read_text(encoding='utf8')
                assert txt.count('&VENT')==3 and txt.count('&SLCF')==3 and 'RESTRICT_TIME_STEP=.TRUE.' in txt
            if app=='fds':
                job=(await run('fds_run',model=edit['solver']))['job']
                for i in range(60):
                    await asyncio.sleep(1)
                    st=await run('job_status',job=job)
                    if st['exit_code'] is not None:break
                assert st['exit_code']==0 and 'completed successfully' in st['tail']
                await run('hrr_audit',result=job+'/project_hrr.csv',target_kw=100,rise_s=1)
            if app=='pathfinder':
                mc=await run('pathfinder_variants',project='pf_example/cornering.pth',count=2,seed=42)
                assert mc['code']==0 and len([x for x in mc['outputs'] if x.endswith('.pth')])==2
                res=await run('pathfinder_native',project='pf_example/encounter.pth',interval_s=.05)
                assert res['occupants']==2 and res['max_exit_delta_s']==0
                await run('pathfinder_results',pfr=res['pfr'])
                single=await run('pathfinder_run',model=res['native'])
                multi=await run('pathfinder_batch',models=[res['native']])
                for _ in range(40):
                    await asyncio.sleep(.5)
                    one=await run('job_status',job=single['job'])
                    many=(await run('batch_status',batch=multi['batch']))['items'][0]
                    if one['exit_code'] is not None and many['state']['status']=='exited':break
                assert one['exit_code']==many['state']['code']==0
                assert all(any(name.endswith('_occupants.csv') for name in row['files']) for row in (one,many))
                track=await run('pathfinder_track',detailed=res['detailed'],summary=res['summary'],height_m=1.6,delay_s=6)
                match=await run('volume_match',smv=job+'/project.smv',trajectory=track['trajectory'])
                assert match['matched']==track['rows'] and match['unmatched']==0
                import csv
                with (CASES/match['output']).open() as f: rows=list(csv.DictReader(f))
                for who in ('0','1'):
                    data=[r for r in rows if r['id']==who]
                    print('STATS',who,len(data),max(float(r['T_C']) for r in data),min(float(r['VIS_m']) for r in data),max(float(r['CO_ppm']) for r in data))
    print('PASS')
asyncio.run(main())


