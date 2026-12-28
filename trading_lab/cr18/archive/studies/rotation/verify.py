from rotation import *
from checks import one_episode
from numpy.testing import assert_allclose
assert days.is_unique and days.is_monotonic_increasing and len(data)==4025
assert not data.iloc[:,:4].isna().any().any()
assert (data.iloc[:,:4]>0).all().all()
assert (ratio<.35).sum()==941 and (ratio>.70).sum()==57
assert len(one_episode(365))==5
s={k:run(*args) for k,args in models().items()}
for k,t in s.items():
    assert (t.nav>0).all() and (t.cy+t.hl<=1+1e-9).all() and (t[['cy','hl']]>=-1e-10).all().all()
    if k not in ['MA','60equity','VolTilt60']: assert_allclose(t.cy+t.hl,1)
assert_allclose(s['BH'].nav,(total/total.iloc[0]).mean(axis=1),atol=1e-10)
assert_allclose(s['HL'].nav,total.HLTR/total.HLTR.iloc[0],atol=1e-10)
assert_allclose(s['CY'].nav,total.CYTR/total.CYTR.iloc[0],atol=1e-10)
assert s['Hold'].query('trade>0').index.strftime('%Y-%m-%d').tolist()==['2010-07-19','2021-01-22','2024-01-08','2026-05-14']
assert_allclose([s[k].nav.iloc[-1] for k in ['Hold','50','VolTilt']],[11.14675043,3.75908371,5.22324740],atol=1e-7)
for k in ['VolTilt','Flat','InvVol','Tilt','50']:
    test=s[k].query('trade>0')
    idx=days.get_indexer(test.index)
    assert np.isin(idx,me+1).all()
    assert_allclose(models()[k][0][idx-1],test[['cy','hl']])
print('OK')
