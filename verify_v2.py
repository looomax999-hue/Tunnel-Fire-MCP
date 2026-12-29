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
                spec=await run('tunnel_cases',length_m=12,width_m=4,height_m=3,cell_m=.25,end_s=8,fire_kw=[100],wind_ms=[0,1],rise_s=1)
                models=[c['model'] for c in spec['cases']]
                for m in models:assert (await run('pyrosim_inspect_export',model=m))['records']['DEVC']==9
            if app=='fds':
                for m in models:assert (await run('fds_validate',model=m))['code']==0
                batch=await run('fds_batch',models=models)
                for _ in range(100):
                    await asyncio.sleep(1)
                    items=(await run('batch_status',batch=batch['batch']))['items']
                    if all(i['state']['status']=='exited' for i in items):break
                for i,item in enumerate(items):
                    d=item['folder']
                    assert item['state']['code']==0 and 'completed successfully' in (CASES/d/'console.log').read_text()
                    summary=await run('csv_summary',result=f'{d}/tunnel0{i}_hrr.csv',column='HRR',header_row=2)
                    assert summary['max']>0
                    await run('hrr_audit',result=f'{d}/tunnel0{i}_hrr.csv',target_kw=100,rise_s=1)
                    print('RESULT',d,summary)
            if app=='pathfinder':
                import csv
                demo=CASES/items[1]['folder']/'sample_track.csv'
                demo.write_text('id,time,x,y,z\nA,0,3,2,1.75\nA,4.15,6,2,1.75\nA,6,9,2,1.75\nA,7,12,2,1.75\nA,9,9,2,1.75\n')
                args=dict(manifest=spec['manifest'],model=models[1],devices=items[1]['folder']+'/tunnel01_devc.csv',trajectory=str(demo.relative_to(CASES)),max_distance_m=1.5)
                r=await run('exposure_match',**args)
                assert r['matched']==3 and r['unmatched']==2
                with (CASES/r['output']).open() as f:rows=list(csv.DictReader(f))
                assert [x['status'] for x in rows][-2:]==['outside_radius','outside_time']
                args['model']=models[0]
                assert (await s.call_tool('exposure_match',args)).isError
                v=await run('pathfinder_variants',project='pf_example/cornering.pth',count=1)
                print('Vendor Monte Carlo (separate diagnostic)',v)
    print('PASS: FDS batch, FDS exchange and synthetic trajectory; not native Pathfinder simulation')
asyncio.run(main())

