import asyncio,sys,json,os
from settings import ROOT,CASES
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    opts=StdioServerParameters(command=sys.executable,args=['-I',str(ROOT/'server.py')],env=dict(os.environ))
    async with stdio_client(opts) as streams,ClientSession(*streams) as s:
        result=await s.initialize()
        tools=[x.name for x in (await s.list_tools()).tools]
        print(result.serverInfo.name,len(tools))
        assert len(tools)==len(set(tools))==31
        async def call(name,**args):
            r=await s.call_tool(name,args)
            assert not r.isError,r.content
            return json.loads(r.content[0].text)
        health=await call('tunnel_ping')
        print(health)
        assert health['fds']['code']==0 and health['pyrosim']['app'] and health['pathfinder']['java']['code']==0 and health['validator']
        if '--full' in sys.argv:
            assert not (await call('cancel_job',job='unknown'))['requested']
            for batch in [False,True]:
                if batch:job=(await call('fds_batch',models=['corridor4.fds']*2))['batch']
                else:job=(await call('fds_run',model='corridor4.fds'))['job']
                await asyncio.sleep(.35)
                print(await call('cancel_job',job=job))
                if batch:
                    states=[r['state']['status'] for r in (await call('batch_status',batch=job))['items']]
                    assert states==['cancelled']*2,states
                else:assert (await call('job_status',job=job))['state']['status']=='cancelled'
            for bad in ['../probe.fds','C:/Windows/win.ini']:
                assert (await s.call_tool('fds_run',{'model':bad})).isError
            print('Cancellation and input checks passed')
    print('PASS')
asyncio.run(main())
