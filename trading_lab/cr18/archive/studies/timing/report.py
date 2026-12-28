from tables import *
def calc():
    z=daily('curves_live')
    r=pd.concat([stats(a).assign(起点=a.index[0],终点=a.index[-1]) for a in [z,z.loc[:'2024-12-31'],z.loc['2024-12-31':],z.loc['2022-01-28':],daily('curves_long'),daily('curves_long').loc[:'2022-01-28']]])
    save(r,'periods')
    for s in ['live','long']:
        w=pd.read_csv('rolling_'+s+'.csv',index_col=0)
        print(w.groupby(level=0)['pass'].agg(['sum','count']).loc[['M','S5','S6']])
    t=pd.read_csv('lots/signals.csv',index_col=0,parse_dates=[0])
    assert (t==daily('states').loc[t.index,t.columns]).all().all()
    a=load('all_tests')
    assert len(a)==620 and a.path.nunique()==345
    assert a.all_pass.sum()==11 and a[a.all_pass].path.nunique()==7
    assert a[a.all_pass].n.min()==5
    for span in ['long','live']:
        for key in ['M','S5','S6']:
            pos=daily('positions_'+span+'_'+key)
            assert (pos.iloc[:,:5].sum(axis=1)-1).abs().max()<1e-8
            assert (pos['510880']*pos['511260']).max()==0
    f=load('local').iloc[1:]
    print(f.filter(like='pass').all(axis=1).groupby(f.index.str[:2]).sum())
if __name__=='__main__':calc()
