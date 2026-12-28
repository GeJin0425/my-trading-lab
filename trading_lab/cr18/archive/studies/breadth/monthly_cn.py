"""供直接阅读的中文月表。保留原始详细数值见 targets.csv。"""
import pandas as pd
from pathlib import Path
root=Path(__file__).resolve().parent
s=pd.read_csv(root/'targets.csv')
def pct(x):
    return x.map(lambda v:'' if pd.isna(v) else f'{v:.2%}')
d=pd.DataFrame({
    '观察日期':s.Date,'信号状态':s.status.map({'closed':'完整月末','indicative':'月内试算，未执行'}),
    '回测执行日':s.execution,
    '创业板目标仓位':pct(s.cy_weight),'中证红利目标仓位':pct(s.hl_weight),'现金目标仓位':pct(s.cash),
    '股票总仓位':pct(s.stock),'创业板宽度':pct(s.cy200),'红利宽度':pct(s.hl200),
    '当期宽度差（百分点）':(s.spread*100).round(2),'近三期平均宽度差（百分点）':(s.spread3*100).round(2),
    '创业板价格指数÷红利价格指数':s.R.round(5),
    '按逆波动率计算的创业板占比':pct(s.inverse),'比值调整后的创业板占比':pct(s.base),
    '宽度调整幅度（百分点）':(s['shift']*100).round(2),'股票内创业板最终占比':pct(s.w),
    '股票组合近60日年化波动率':pct(s.vol60),
    '创业板在200日线上方（只）':s.cyAbove,'创业板有效样本（只）':s.cyN,
    '红利在200日线上方（只）':s.hlAbove,'红利有效样本（只）':s.hlN,
    '红利成分代理来源':s.Date.map(lambda a:'基金定期持仓延后四个月' if a<'2019-12' else '515180申赎清单')
})
d.iloc[::-1].to_csv(root/'breadth-monthly.csv',index=False,encoding='utf-8-sig')
