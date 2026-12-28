from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent
for script in ['rules.py','engine.py','robustness.py','evidence/episodes.py','evidence/fixed_horizon.py','lots/compare.py','deliver.py']:
    subprocess.run([sys.executable, str(root/script)],cwd=root,check=True)
