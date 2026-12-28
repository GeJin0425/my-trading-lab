from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent
for p in ['model.py','screen.py','explore.py','stress.py','tables.py','lots/compare.py','report.py']:
    subprocess.run([sys.executable,str(root/p)],cwd=root,check=True)
