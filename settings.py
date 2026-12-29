import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
cfg=json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
CASES=(ROOT/cfg['cases']).resolve()
INT=Path(cfg['integrations'])
P=Path(cfg['pyrosim'])/'PyroSim.exe'
D=Path(cfg['pathfinder'])
F=ROOT/'runtime/fds_openmp.exe'
