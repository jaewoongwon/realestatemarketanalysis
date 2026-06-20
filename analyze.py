#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""10.15 대책 전후(25Q1 vs 26Q1) 강남구·노원구 실거래 분석"""
import json, statistics, os
BASE = os.path.dirname(os.path.abspath(__file__))
trade = json.load(open(os.path.join(BASE, "data/trade.json")))
rent  = json.load(open(os.path.join(BASE, "data/rent.json")))

def num(s):
    try: return float(str(s).replace(",", "").strip())
    except: return None

PERIODS = {"25Q1": ["202501","202502","202503"], "26Q1": ["202601","202602","202603"]}
GUS = ["강남구", "노원구"]
def period_of(ymd):
    for p, ms in PERIODS.items():
        if ymd in ms: return p
    return None

def med(xs): return round(statistics.median(xs), 1) if xs else None
def mean(xs): return round(statistics.mean(xs), 1) if xs else None

result = {"meta": {"periods": PERIODS, "gus": GUS,
          "policy": "2025.10.15 주택시장 안정화 대책 (효력 10.16~)"}, "trade": {}, "rent": {}, "monthly": {}}

# ---- 매매 분석 ----
for gu in GUS:
    for p in PERIODS:
        rows = [x for x in trade if x["_gu"]==gu and period_of(x["_ymd"])==p]
        amts_eok = [num(x["dealAmount"])/10000 for x in rows if num(x["dealAmount"])]   # 억
        ppa = []  # ㎡당 만원
        for x in rows:
            a, ar = num(x["dealAmount"]), num(x["excluUseAr"])
            if a and ar: ppa.append(a/ar)
        # 가격대 구간
        b15 = sum(1 for v in amts_eok if v <= 15)
        b1525 = sum(1 for v in amts_eok if 15 < v <= 25)
        b25 = sum(1 for v in amts_eok if v > 25)
        n = len(amts_eok)
        cancel = sum(1 for x in rows if x.get("cdealType")=="O")
        result["trade"][f"{gu}_{p}"] = {
            "건수": len(rows),
            "거래금액_중위_억": med(amts_eok), "거래금액_평균_억": mean(amts_eok),
            "㎡당_중위_만원": med(ppa), "㎡당_평균_만원": mean(ppa),
            "구간_15억이하": b15, "구간_15_25억": b1525, "구간_25억초과": b25,
            "구간_15억이하_비중": round(100*b15/n,1) if n else 0,
            "구간_15_25억_비중": round(100*b1525/n,1) if n else 0,
            "구간_25억초과_비중": round(100*b25/n,1) if n else 0,
            "계약해제_건": cancel, "계약해제율": round(100*cancel/len(rows),2) if rows else 0,
        }

# ---- 전월세 분석 ----
for gu in GUS:
    for p in PERIODS:
        rows = [x for x in rent if x["_gu"]==gu and period_of(x["_ymd"])==p]
        jeonse = [x for x in rows if num(x["monthlyRent"])==0]
        wolse  = [x for x in rows if num(x["monthlyRent"]) and num(x["monthlyRent"])>0]
        # 전세 ㎡당 보증금(만원)
        jppa = []
        for x in jeonse:
            d, ar = num(x["deposit"]), num(x["excluUseAr"])
            if d and ar: jppa.append(d/ar)
        renew = sum(1 for x in rows if (x.get("useRRRight") or "").strip()=="사용")
        result["rent"][f"{gu}_{p}"] = {
            "건수": len(rows), "전세_건": len(jeonse), "월세_건": len(wolse),
            "월세비중": round(100*len(wolse)/len(rows),1) if rows else 0,
            "전세_㎡당보증금_중위_만원": med(jppa),
            "전세_보증금_중위_억": med([num(x["deposit"])/10000 for x in jeonse if num(x["deposit"])]),
            "갱신청구권사용_건": renew,
        }

# ---- 전세가율 proxy = 전세 ㎡당보증금 / 매매 ㎡당가 ----
for gu in GUS:
    for p in PERIODS:
        t = result["trade"][f"{gu}_{p}"]["㎡당_중위_만원"]
        j = result["rent"][f"{gu}_{p}"]["전세_㎡당보증금_중위_만원"]
        ratio = round(100*j/t,1) if (t and j) else None
        result["rent"][f"{gu}_{p}"]["전세가율_proxy"] = ratio

# ---- 월별 거래량 추이 ----
allm = ["202501","202502","202503","202601","202602","202603"]
for gu in GUS:
    result["monthly"][gu] = {
        "매매": [sum(1 for x in trade if x["_gu"]==gu and x["_ymd"]==m) for m in allm],
        "전월세": [sum(1 for x in rent if x["_gu"]==gu and x["_ymd"]==m) for m in allm],
        "labels": ["25.1","25.2","25.3","26.1","26.2","26.3"],
    }

# ---- 변화율 요약 ----
def chg(a, b): return round(100*(b-a)/a,1) if a else None
summary = {}
for gu in GUS:
    t25, t26 = result["trade"][f"{gu}_25Q1"], result["trade"][f"{gu}_26Q1"]
    r25, r26 = result["rent"][f"{gu}_25Q1"], result["rent"][f"{gu}_26Q1"]
    summary[gu] = {
        "매매거래량_변화율": chg(t25["건수"], t26["건수"]),
        "매매거래량": [t25["건수"], t26["건수"]],
        "㎡당중위가_변화율": chg(t25["㎡당_중위_만원"], t26["㎡당_중위_만원"]),
        "㎡당중위가": [t25["㎡당_중위_만원"], t26["㎡당_중위_만원"]],
        "25억초과비중_변화_pp": round(t26["구간_25억초과_비중"]-t25["구간_25억초과_비중"],1),
        "25억초과비중": [t25["구간_25억초과_비중"], t26["구간_25억초과_비중"]],
        "월세비중_변화_pp": round(r26["월세비중"]-r25["월세비중"],1),
        "월세비중": [r25["월세비중"], r26["월세비중"]],
        "전세가율_proxy": [r25.get("전세가율_proxy"), r26.get("전세가율_proxy")],
    }
result["summary"] = summary

with open(os.path.join(BASE, "data/analysis.json"), "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

# 콘솔 출력
print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
print("\n매매 상세:")
for k,v in result["trade"].items():
    print(f"  {k}: {v['건수']}건 / 중위 {v['거래금액_중위_억']}억 / ㎡당중위 {v['㎡당_중위_만원']}만 / 25억+ {v['구간_25억초과_비중']}% / 해제율 {v['계약해제율']}%")
