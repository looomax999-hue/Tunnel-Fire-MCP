"""Local Codex registration. Configuration updates are opt-in and backed up."""
import sys,os,tomllib,json,datetime,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
home=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))
target=home/'config.toml'
exe=root/'.venv/Scripts/python.exe'
if not exe.is_file():raise SystemExit('Run install.ps1 first')
old=target.read_bytes() if target.exists() else b''
name='tunnel-fire-mcp'
values=dict(command=exe.as_posix(),args=['-I', (root/'server.py').as_posix()],startup_timeout_sec=45,tool_timeout_sec=300)
def table(b):return tomllib.loads(b.decode('utf-8-sig')).get('mcp_servers',{}).get(name)
block='\n[mcp_servers.'+name+']\n'+''.join(k+' = '+json.dumps(v,ensure_ascii=False)+'\n' for k,v in values.items())
before=table(old)
if '--remove' in sys.argv:
    if before is None:print('Not registered');sys.exit()
    if before!=values or block.encode() not in old:raise SystemExit('Changed configuration; refusing to remove')
    new=old.replace(block.encode(),b'',1)
    assert table(new) is None
else:
    if before==values:print('Already registered');sys.exit()
    if before is not None:raise SystemExit('Another registration exists. Not overwritten.')
    new=old+block.encode()
    assert table(new)==values
print(target,block)
if '--apply' not in sys.argv:sys.exit()
home.mkdir(parents=True,exist_ok=True)
if old:
    backup=home/('config.toml.bak-tunnel-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    with backup.open('xb') as f:f.write(old)
    print('Backup',backup)
with tempfile.NamedTemporaryFile(dir=home,delete=False) as f:
    f.write(new)
if (target.read_bytes() if target.exists() else b'')!=old:raise SystemExit('Config changed during update')
os.replace(f.name,target)
if target.read_bytes()!=new:raise SystemExit('Configuration verification failed')
print('Configuration verified')
