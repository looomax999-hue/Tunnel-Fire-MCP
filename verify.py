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
            await run(app+'_ping')
            if app=='pyrosim':
                await run('pyrosim_inspect_export',model='probe.fds')
                model=(await run('pyrosim_variant',model='probe.fds',seconds=0.3))['model']
                assert 'T_END=0.2' in (CASES/'probe.fds').read_text()
                assert (await s.call_tool('pyrosim_inspect_export',{'model':'../probe.fds'})).isError
            if app=='fds':
                await run('fds_validate',model=model)
                job=(await run('fds_run',model=model))['job']
                for _ in range(30):
                    await asyncio.sleep(.5)
                    st=await run('job_status',job=job)
                    if st['exit_code'] is not None:break
                assert st['exit_code']==0 and 'completed successfully' in st['tail']
                await run('fds_results',job=job)
                await run('csv_summary',result=job+'/probe_devc.csv',column='T_mid',header_row=2)
            if app=='pathfinder':
                assert (await run('pathfinder_clearance',result='synthetic.csv',time_column='Time',remaining_column='Remaining'))['first_zero_time']==2
                assert (await run('csv_summary',result='synthetic.csv',column='Remaining'))['last']==0
    print('PASS')
asyncio.run(main())

