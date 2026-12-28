from screen import *
def second():
    # 探索小模型。固定年线、启动止盈点 6%，买入用原条件的简化版本
    group={}
    for e in ['L','1','12','1R','R']:
        for w in [0,12]:
            for trl in [0,1,2,2.5,3,4]:
                if e in ['L','1','12'] and trl in [0,2.5]:continue
                name='t'+e+'_'+str(trl)+'_'+str(w)
                group[name]=('简化跟踪',dict(entry=e,exit='H' if trl==0 else '3',wait=w,trail=trl))
    return group
if __name__=='__main__':
    g={**universe(),**second()}
    f=pd.DataFrame({k:signal(**arg) for k,(name,arg) in g.items()},index=days)
    out,vs,vl=summarize(f)
    out.insert(0,'n',[count(**k) for _,k in g.values()])
    out.insert(1,'name',[n for n,_ in g.values()])
    out['all_pass']=out.live_pass&out.long_pass&out.early_pass&out.late_pass
    out['minbuffer']=np.array([out[c]-out.loc['M',c]+(.01 if 'CAGR' in c else .02) for c in out.columns if '_CAGR' in c or '_MDD' in c]).min(axis=0)
    out['passed2']=out.live_pass&out.long_pass
    print(len(g),f.T.drop_duplicates().shape[0],out.all_pass.sum(),out.passed2.sum(),f.loc[:,out.all_pass].T.drop_duplicates().shape[0])
    print(out[out.name=='简化跟踪'].sort_values(['minbuffer'],ascending=False).iloc[:10,:10].round(4).to_string())
    print(out[out.all_pass].sort_values(['n','minbuffer'],ascending=[True,False]).iloc[:16,:10].round(4).to_string())
    save(out,'screen_all')
