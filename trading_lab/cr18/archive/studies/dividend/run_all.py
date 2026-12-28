"""离线核对。仅当输入快照不变时采用内置断言。"""
from pathlib import Path
import sys,subprocess,os
import pandas as pd, numpy as np
os.chdir(Path(__file__).resolve().parent)
for step in ['inputs/vol_check.py','early/early.py','simple/simple.py','stresstest/audit.py','blend.py','rules.py','robustness.py','lots/lots.py','lots/verify.py','export_cn.py']:
    print('开始',step,flush=True)
    subprocess.run([sys.executable,step],check=True)
a=pd.read_csv("result/tests.csv",index_col=0)
np.testing.assert_allclose(a.loc[['A_0','A_25','A_50','A_100'],'CAGR'],[.073261238,.100428979,.127911542,.1838206],atol=.000002)
assert len(pd.read_csv('result/reconstructed.csv'))==32
print('本轮复算完成')
