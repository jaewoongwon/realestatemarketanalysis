#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""검증 단계: analyze.py 결과를 독립 재현하고, 방법론 결함을 교정한 지표를 산출한다.
 - A) 계약해제(cdealType='O') 제외 net 거래량
 - B) 신고 성숙도(미등록 비율, 월별 역전)
 - C) 동일단지(aptSeq) 매칭 전세가율
 - D) ㎡당 중위가 부트스트랩 신뢰구간
산출물: data/verify.json  (대시보드가 소비)
"""
import json, os, statistics, random
random.seed(20260620)  # 재현성 고정
BASE = os.path.dirname(os.path.abspath(__file__))
trade = json.load(open(os.path.join(BASE, "data/trade.json")))
rent  = json.load(open(os.path.join(BASE, "data/rent.json")))
analysis = json.load(open(os.path.join(BASE, "data/analysis.json")))

def num(s):
    try: return float(str(s).replace(",", "").strip())
    except: return None
PERIODS = {"25Q1": ["202501","202502","202503"], "26Q1": ["202601","202602","202603"]}
GUS = ["강남구", "노원구"]
def pof(y):
    for p, ms in PERIODS.items():
        if y in ms: return p
def med(xs): return round(statistics.median(xs),1) if xs else None
def chg(a,b): return round(100*(b-a)/a,1) if a else None

out = {"crosscheck": {}, "net_volume": {}, "maturity": {}, "jeonse_matched": {}, "ci": {}, "findings": []}

# ===== 재현 교차검증 (analysis.json 신뢰 안 함) =====
ok = True
for gu in GUS:
    for p in PERIODS:
        n = sum(1 for x in trade if x["_gu"]==gu and pof(x["_ymd"])==p)
        ref = analysis["trade"][f"{gu}_{p}"]["건수"]
        match = (n == ref)
        ok = ok and match
        out["crosscheck"][f"{gu}_{p}_건수"] = {"독립재현": n, "analysis": ref, "일치": match}

# ===== A) 해제 제외 net 거래량 =====
for gu in GUS:
    rec = {}
    for p in PERIODS:
        rows = [x for x in trade if x["_gu"]==gu and pof(x["_ymd"])==p]
        raw = len(rows)
        cancel = sum(1 for x in rows if x.get("cdealType")=="O")
        net = raw - cancel
        rec[p] = {"raw": raw, "해제": cancel, "net": net,
                  "해제율": round(100*cancel/raw,2) if raw else 0}
    rec["raw_변화율"] = chg(rec["25Q1"]["raw"], rec["26Q1"]["raw"])
    rec["net_변화율"] = chg(rec["25Q1"]["net"], rec["26Q1"]["net"])
    out["net_volume"][gu] = rec

# ===== B) 신고 성숙도: rgstDate(등록일) 공란 비율 =====
for gu in GUS:
    rec = {}
    for p in PERIODS:
        rows = [x for x in trade if x["_gu"]==gu and pof(x["_ymd"])==p]
        unreg = sum(1 for x in rows if not (x.get("rgstDate") or "").strip())
        rec[p] = {"건수": len(rows), "미등록": unreg,
                  "미등록비율": round(100*unreg/len(rows),1) if rows else 0}
    # 월별 추이(역전 점검)
    rec["월별"] = {gu: [sum(1 for x in trade if x["_gu"]==gu and x["_ymd"]==m)
                      for m in ["202601","202602","202603"]]}
    out["maturity"][gu] = rec

# ===== C) 동일단지(aptSeq) 매칭 전세가율 =====
# 각 단지별: median(전세 ㎡당보증금)/median(매매 ㎡당가); 공통 단지에 대해 비율의 median
for gu in GUS:
    rec = {}
    for p in PERIODS:
        trows = [x for x in trade if x["_gu"]==gu and pof(x["_ymd"])==p]
        jrows = [x for x in rent if x["_gu"]==gu and pof(x["_ymd"])==p and num(x["monthlyRent"])==0]
        def ppa_by_seq(rows, amt):
            d = {}
            for x in rows:
                a, ar = num(x[amt]), num(x["excluUseAr"])
                if a and ar: d.setdefault(x["aptSeq"], []).append(a/ar)
            return {k: statistics.median(v) for k,v in d.items()}
        tm = ppa_by_seq(trows, "dealAmount")
        jm = ppa_by_seq(jrows, "deposit")
        common = set(tm) & set(jm)
        ratios = [100*jm[s]/tm[s] for s in common if tm[s]]
        rec[p] = {"매칭단지수": len(common), "전세가율_매칭_중위": med(ratios)}
    out["jeonse_matched"][gu] = rec

# ===== D) ㎡당 중위가 부트스트랩 95% CI (분기) =====
def boot_ci(xs, n=2000):
    if not xs: return None
    k = len(xs); meds = []
    for _ in range(n):
        s = [xs[random.randrange(k)] for _ in range(k)]
        meds.append(statistics.median(s))
    meds.sort()
    return [round(meds[int(0.025*n)],1), round(meds[int(0.975*n)],1)]
for gu in GUS:
    rec = {}
    for p in PERIODS:
        rows = [x for x in trade if x["_gu"]==gu and pof(x["_ymd"])==p]
        ppa = [num(x["dealAmount"])/num(x["excluUseAr"]) for x in rows
               if num(x["dealAmount"]) and num(x["excluUseAr"])]
        rec[p] = {"n": len(ppa), "중위": med(ppa), "CI95": boot_ci(ppa)}
    # CI 중첩 여부
    a, b = rec["25Q1"]["CI95"], rec["26Q1"]["CI95"]
    rec["CI중첩"] = (a and b and not (a[1] < b[0] or b[1] < a[0]))
    out["ci"][gu] = rec

# ===== 결함 요약 =====
nv = out["net_volume"]
out["findings"] = [
    {"id":"A","항목":"계약해제 포함","심각도":"중간",
     "근거":f"노원 raw {nv['노원구']['raw_변화율']}% → net {nv['노원구']['net_변화율']}% (강남 {nv['강남구']['raw_변화율']}→{nv['강남구']['net_변화율']}%로 강건)"},
    {"id":"B","항목":"26Q1 신고 미성숙","심각도":"높음",
     "근거":f"미등록 강남 25Q1 {out['maturity']['강남구']['25Q1']['미등록비율']}% vs 26Q1 {out['maturity']['강남구']['26Q1']['미등록비율']}%"},
    {"id":"C","항목":"전세가율 proxy 오류","심각도":"높음",
     "근거":f"강남 매칭 {out['jeonse_matched']['강남구']['25Q1']['전세가율_매칭_중위']}→{out['jeonse_matched']['강남구']['26Q1']['전세가율_매칭_중위']}%(하락) vs proxy 33.1→33.8%(상승): 방향 반대"},
    {"id":"D","항목":"중위가 유의성","심각도":"중간",
     "근거":f"강남 CI 중첩={out['ci']['강남구']['CI중첩']} → +2.7%는 유의하지 않을 수 있음"},
]
out["crosscheck_all_pass"] = ok

with open(os.path.join(BASE, "data/verify.json"), "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

# 콘솔 리포트
print("교차검증 전부 일치:", ok)
print("\n[A] 해제 제외 net 거래량 변화율")
for gu in GUS:
    print(f"  {gu}: raw {nv[gu]['raw_변화율']}% → net {nv[gu]['net_변화율']}%  (해제 25Q1 {nv[gu]['25Q1']['해제']} / 26Q1 {nv[gu]['26Q1']['해제']})")
print("\n[B] 신고 미성숙(미등록 비율)")
for gu in GUS:
    m=out["maturity"][gu]; print(f"  {gu}: 25Q1 {m['25Q1']['미등록비율']}% vs 26Q1 {m['26Q1']['미등록비율']}% / 26Q1 월별 {m['월별'][gu]}")
print("\n[C] 동일단지 매칭 전세가율")
for gu in GUS:
    j=out["jeonse_matched"][gu]; print(f"  {gu}: 25Q1 {j['25Q1']['전세가율_매칭_중위']}% (단지{j['25Q1']['매칭단지수']}) → 26Q1 {j['26Q1']['전세가율_매칭_중위']}% (단지{j['26Q1']['매칭단지수']})")
print("\n[D] ㎡당 중위가 95% CI")
for gu in GUS:
    c=out["ci"][gu]; print(f"  {gu}: 25Q1 {c['25Q1']['중위']} {c['25Q1']['CI95']} vs 26Q1 {c['26Q1']['중위']} {c['26Q1']['CI95']} / 중첩={c['CI중첩']}")
