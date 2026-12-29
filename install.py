import argparse,sys,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--online',action='store_true')
p.add_argument('--skip-register',action='store_true')
p.add_argument('--no-pause',action='store_true')
a=p.parse_args()
root=Path(__file__).resolve().parent
os.chdir(root)
def run(*args):
    subprocess.run(args,check=True)
run(sys.executable,'-I','setup_local.py',*(['--online'] if a.online else []))
exe=root/'.venv/Scripts/python.exe'
run(exe,'check.py')
if not a.skip_register:run(exe,'-I','register.py','--apply')
