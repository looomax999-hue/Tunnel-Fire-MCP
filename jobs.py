"""Managed solver queues. Never use a PID supplied by a client."""
import os,subprocess,threading,json,atexit,time
active={}
lock=threading.RLock()
def record(folder,**state):
    p=folder/'state.tmp'
    p.write_text(json.dumps(state))
    p.replace(folder/'state.json')
def start(folder,steps):
    event=threading.Event()
    def worker():
        failed=False
        try:
            for d,cmd in steps:
                if event.is_set():
                    record(d,status='cancelled')
                    continue
                try:
                    with (d/'console.log').open('wb') as out:
                        proc=subprocess.Popen(cmd,cwd=d,env=dict(os.environ,OMP_NUM_THREADS='1',APPDATA=str(d/'prefs')),
                            stdin=subprocess.DEVNULL,stdout=out,stderr=out)
                        try:
                            record(d,status='running',pid=proc.pid)
                            stopped=False
                            while proc.poll() is None:
                                if event.wait(.1) and proc.poll() is None:
                                    stopped=True
                                    proc.terminate()
                                    break
                            code=proc.wait()
                        finally:
                            if proc.poll() is None:proc.kill();proc.wait()
                    tmp=d/'exit.tmp'
                    tmp.write_text(str(code))
                    tmp.replace(d/'exit.code')
                    failed |= code!=0
                    record(d,status='cancelled' if stopped else 'exited',code=code)
                except Exception as e:
                    failed=True
                    record(d,status='error',error=str(e))
            if steps[0][0]!=folder:
                record(folder,status='cancelled' if event.is_set() else 'failed' if failed else 'exited')
        finally:
            with lock:active.pop(folder.name,None)
    for d,_ in steps:record(d,status='queued')
    thread=threading.Thread(target=worker,daemon=True)
    with lock:active[folder.name]=(event,thread)
    thread.start()
def cancel(job:str)->dict:
    """Stop a background solver or serial batch owned by this server process. Partial outputs remain."""
    with lock:
        item=active.get(job)
        if not item:return dict(job=job,requested=False,reason='Not active in this server')
        item[0].set()
    item[1].join(5)
    return dict(job=job,requested=True,finished=not item[1].is_alive())
def shutdown():
    with lock:keys=list(active)
    for key in keys:cancel(key)
atexit.register(shutdown)
