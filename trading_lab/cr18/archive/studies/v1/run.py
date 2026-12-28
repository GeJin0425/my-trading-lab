"""离线运行 python run.py，重建 results 下的中文 CSV。"""
import numpy as np
import pandas as pd
from model import (ROOT, LABEL, START, BENCH, FIRST_BOND, bench, by_day, execution, state,
                   R, ratio, quotes, monthly, plans, adjustment, inv, simulate, load)

OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)
def save(table, filename):
    table.to_csv(OUT/(filename+".csv"), index=False, encoding="utf-8-sig", float_format="%.6f")

def date_text(value):
    return pd.Timestamp(value).strftime("%Y-%m-%d")

def rolling_drawdown(df):
    return df / df.cummax() - 1

def daily_table(v, detail, refs):
    days = v.index
    result = pd.DataFrame(index=days)
    result["交易日"] = days.strftime("%Y-%m-%d")
    for k, name in LABEL.items():
        result[name+"净值"] = v[k].round(6)
    for k, name in LABEL.items():
        result[name+"回撤%"] = (100*rolling_drawdown(v[k])).round(4)
    for name in BENCH:
        result[name+"净值"] = refs[name].round(6)
    result["当日价格比值"] = ratio.loc[days].round(6)
    latest = by_day.reindex(days, method="ffill")
    result["已执行的月末观测日"] = latest.dt.strftime("%Y-%m-%d")
    result["已执行的月末比值"] = latest.map(R).round(6)
    result["当日执行月度调仓"] = np.where(days.isin(execution.values), "是", "否")
    holding = np.where(state.loc[days] == 1, "上证红利ETF", np.where(days < FIRST_BOND, "国债指数代理", "国债ETF"))
    result["收盘后红利仓持有"] = np.where(detail[:, 1, 0] > 0, "起始中证红利", holding)
    for i, name in enumerate(LABEL.values()):
        for j, asset in enumerate(["创业板", "起始中证红利", "上证红利", "国债", "现金"]):
            result[name+"_"+asset+"%"] = (detail[:,j,i]*100).round(4)
    for c in result.select_dtypes("number"):
        result[c] = result[c].map(("{:.4f}" if c.endswith("%") else "{:.6f}").format)
    return result

def performance(series):
    yr = (series.index[-1] - series.index[0]).days / 365.25
    dd = rolling_drawdown(series)
    trough = dd.idxmin()
    return {"期末净值":series.iloc[-1], "累计收益%":100*(series.iloc[-1]-1),
            "年化收益%":100*(series.iloc[-1]**(1/yr)-1), "最大回撤%":100*dd.min(),
            "年化波动率%":100*series.pct_change().std()*np.sqrt(242),
            "回撤前高点":date_text(series.loc[:trough].idxmax()), "回撤低点":date_text(trough)}

def grouped_returns(df, span, freq):
    rows=[]
    prev=df.index[0]
    periods = df.index.to_period(freq)
    for key, group in df.groupby(periods):
        stop=group.index[-1]
        if stop==prev:
            continue
        row={"样本":span,"期间":str(key),"基准收盘日":date_text(prev),"期末收盘日":date_text(stop)}
        block=df.loc[prev:stop]
        for name in df:
            row[name+"收益%"] = 100*(block[name].iloc[-1]/block[name].iloc[0]-1)
        for name in LABEL.values():
            row[name+"期内最大回撤%"]=100*rolling_drawdown(block[name]).min()
        rows.append(row)
        prev=stop
    return rows

def outputs():
    summary, annual, by_month, tests, checks=[], [], [], [], []
    for span, start in START.items():
        tag=start[:4]+"年起"
        v, detail=simulate(span)
        refs=bench.loc[v.index]
        refs=refs/refs.iloc[0]
        assert refs.notna().all().all()
        frozen=load("check_"+span)
        def verify(a,b,name):
            assert a.index.equals(b.index) and a.columns.equals(b.columns)
            e=(a-b).abs().max()
            assert e.max() < 1e-8, e
            for code in e.index:
                checks.append({"样本":tag,"核对项":name,"序列":LABEL.get(code,code),
                               "交易日数":len(a),"最大绝对差":f"{e[code]:.3e}","结果":"通过"})
        verify(v,frozen[v.columns],"每日组合净值")
        verify(refs,load("bench_"+span),"基准归一化净值")
        save(daily_table(v, detail, refs), "每日持仓与净值_"+tag)
        both=pd.concat([v.rename(columns=LABEL),refs],axis=1)
        for i,name in enumerate(both.columns):
            stats={"样本":tag, "起始收盘日":start, "截止收盘日":date_text(v.index[-1]), "交易日数":len(v),
                   "序列":name, **performance(both[name])}
            if i<len(LABEL):
                stats["平均创业板仓位%"]=100*detail[:,0,i].mean()
                stats["平均股票仓位%"]=100*detail[:,:3,i].sum(axis=1).mean()
                stats["年均双边成交额倍数"]=detail[1:,6,i].sum()*365.25/(v.index[-1]-v.index[0]).days
            summary.append(stats)
        annual.extend(grouped_returns(both, tag, "Y"))
        by_month.extend(grouped_returns(both, tag, "M"))
        low=execution.loc[R.loc[execution.index] < .35]
        lastyear=set(low[low.dt.year==2024])
        assert pd.Timestamp("2024-09-02") in lastyear
        for key, text, reverted in [
            ("full", "按各自规则执行", set()),
            ("noAug24","仅2024年9月2日采用原五参数目标",{pd.Timestamp("2024-09-02")}),
            ("no2024","2024年全部低位执行日采用原五参数目标",lastyear),
        ]:
            alt=simulate(span, reverted)[0] if reverted else v
            if reverted:
                expected=frozen[[c+"_"+key for c in LABEL]].copy()
                expected.columns=list(LABEL)
                verify(alt,expected,text)
            for k,name in LABEL.items():
                stats=performance(alt[k])
                baseline=performance(v["S5"])
                tests.append({"样本":tag,"情景":text,"方案":name,"替换执行月数":len(reverted) if k!="S5" else 0,
                              "年化收益%":stats["年化收益%"],"最大回撤%":stats["最大回撤%"],
                              "年化较原五参数差值_百分点":stats["年化收益%"]-baseline["年化收益%"],
                              "年化较本方案常规执行差值_百分点":stats["年化收益%"]-performance(v[k])["年化收益%"],
                              "期末净值":stats["期末净值"]})
    save(pd.DataFrame(summary),"01_三方案与基准")
    save(pd.DataFrame(annual),"02_年度收益与回撤")
    save(pd.DataFrame(by_month),"03_月度收益与回撤")
    save(pd.DataFrame(tests),"04_2024年9月调仓敏感性")
    save(pd.DataFrame(checks),"07_复算核对")
    active=monthly.loc[execution.index]
    orders=pd.DataFrame({"月末观测日":active.index.strftime("%Y-%m-%d"),
                         "执行日":execution.dt.strftime("%Y-%m-%d"),"价格比值":R.loc[active.index],
                         "低于0.35":np.where(R.loc[active.index]<.35,"是","否"),
                         "创业板宽度%":100*active.cy200,"中证红利宽度%":100*active.hl200,
                         "创业板逆波动率比例%":100*inv.loc[active.index],
                         "原宽度调整_百分点":100*adjustment.loc[active.index]},index=active.index)
    for k,name in LABEL.items():
        for col,label in [("budget","控波前创业板比例"),("vol","估算年化波动率"),("cy","创业板目标"),
                          ("hl","红利仓目标"),("cash","现金目标")]:
            orders[name+"_"+label+"%"]=100*plans[k][col]
    save(orders,"05_月末信号与下期目标")
    series=quotes.loc["2011-01-01":]
    hist=pd.DataFrame({"交易日":series.index.strftime("%Y-%m-%d"),"创业板指收盘":series.CY,
                       "中证红利收盘":series.HL,"价格比值":ratio.loc[series.index],
                       "比值区间":np.select([ratio.loc[series.index]<.35,ratio.loc[series.index]>.70],
                                         ["低于0.35","高于0.70"],"0.35至0.70"),
                       "纳入月末信号表":np.where(series.index.isin(execution.index),"是","否")})
    save(hist,"06_价格比值_2011年起")
    print("完成两段回测和逐日核对，结果保存在",OUT)

if __name__=="__main__":
    outputs()
