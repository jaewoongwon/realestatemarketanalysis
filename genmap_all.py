#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""25개구 매매로 구별 변화율 지표 산출 + 무결성 점검 → mapdata.json(choropleth) 갱신"""
import json, os, statistics
BASE = os.path.dirname(os.path.abspath(__file__))
trade = json.load(open(os.path.join(BASE,"data/trade_all.json")))
mapd  = json.load(open(os.path.join(BASE,"data/mapdata.json")))

def num(s):
    try: return float(str(s).replace(",","").strip())
    except: return None
Q={"25Q1":["202501","202502","202503"],"26Q1":["202601","202602","202603"]}
def pof(y):
    for p,ms in Q.items():
        if y in ms: return p
def med(xs): return round(statistics.median(xs),1) if xs else None
def chg(a,b): return round(100*(b-a)/a,1) if a else None

GUS = sorted(set(x["_gu"] for x in trade))
# 무결성: 25구 × 6개월 셀 존재 확인
months=["202501","202502","202503","202601","202602","202603"]
cells={}
for x in trade:
    cells[(x["_gu"],x["_ymd"])]=cells.get((x["_gu"],x["_ymd"]),0)+1
missing=[(g,m) for g in GUS for m in months if (g,m) not in cells]
print("자치구 수:", len(GUS), "| 누락 셀:", missing if missing else "없음")

metrics={}
for gu in GUS:
    rec={}
    for p in Q:
        rows=[x for x in trade if x["_gu"]==gu and pof(x["_ymd"])==p]
        net=[x for x in rows if x.get("cdealType")!="O"]
        ppa=[num(x["dealAmount"])/num(x["excluUseAr"]) for x in rows
             if num(x["dealAmount"]) and num(x["excluUseAr"])]
        amts=[num(x["dealAmount"])/10000 for x in rows if num(x["dealAmount"])]
        rec[p]={"raw":len(rows),"net":len(net),"ppa_med":med(ppa),
                "med_eok":med(amts),"over25_pct":round(100*sum(1 for v in amts if v>25)/len(amts),1) if amts else 0}
    rec["vol_chg"]=chg(rec["25Q1"]["raw"], rec["26Q1"]["raw"])
    rec["vol_chg_net"]=chg(rec["25Q1"]["net"], rec["26Q1"]["net"])
    rec["price_chg"]=chg(rec["25Q1"]["ppa_med"], rec["26Q1"]["ppa_med"])
    metrics[gu]=rec

# 다이버징 색상(거래량 변화율): 음(빨강)~0(회색)~양(초록)
def color(v):
    if v is None: return "#3a3f47"
    # 클램프 [-80,80]
    t=max(-80,min(80,v))
    if t<0:
        f=(-t)/80  # 0..1
        # gray(#4b5563) -> red(#b91c1c)
        return lerp("#4b5563","#b91c1c",f)
    else:
        f=t/80
        return lerp("#4b5563","#15803d",f)
def lerp(c1,c2,f):
    a=[int(c1[i:i+2],16) for i in (1,3,5)]
    b=[int(c2[i:i+2],16) for i in (1,3,5)]
    r=[round(a[i]+(b[i]-a[i])*f) for i in range(3)]
    return "#%02x%02x%02x"%(r[0],r[1],r[2])

for f in mapd["features"]:
    m=metrics.get(f["name"])
    if m:
        f["vol_chg"]=m["vol_chg"]; f["vol_chg_net"]=m["vol_chg_net"]
        f["price_chg"]=m["price_chg"]; f["over25_pct_26"]=m["26Q1"]["over25_pct"]
        f["vol25"]=m["25Q1"]["raw"]; f["vol26"]=m["26Q1"]["raw"]
        f["med_eok_26"]=m["26Q1"]["med_eok"]
        f["choro"]=color(m["vol_chg"])
    else:
        f["choro"]="#3a3f47"

mapd["choro_domain"]=[-80,0,80]
with open(os.path.join(BASE,"data/mapdata.json"),"w") as fp:
    json.dump(mapd, fp, ensure_ascii=False)

# 요약 출력
print("\n구별 매매 거래량 변화율(raw) — 정렬:")
for gu,_ in sorted(metrics.items(), key=lambda kv:(kv[1]['vol_chg'] if kv[1]['vol_chg'] is not None else 0)):
    m=metrics[gu]
    print(f"  {gu:5s} {m['25Q1']['raw']:5d}→{m['26Q1']['raw']:5d}  vol {str(m['vol_chg'])+'%':>8s}  price {str(m['price_chg'])+'%':>7s}  25억+ {m['26Q1']['over25_pct']}%")
json.dump(metrics, open(os.path.join(BASE,"data/metrics_all.json"),"w"), ensure_ascii=False, indent=2)
