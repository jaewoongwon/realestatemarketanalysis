#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""실거래가 수집기: 매매 상세(15126468) + 전월세(15126474)
대상: 강남구(11680), 노원구(11350) / 기간: 25Q1, 26Q1"""
import requests, json, csv, time, os
import xml.etree.ElementTree as ET

# 공공데이터포털 인증키는 환경변수로 주입한다 (저장소에 키를 커밋하지 않음)
#   export DATA_GO_KR_KEY="<발급받은 Decoding 키>"
KEY = os.environ.get("DATA_GO_KR_KEY", "")
if not KEY:
    raise SystemExit("환경변수 DATA_GO_KR_KEY 가 설정되지 않았습니다. export DATA_GO_KR_KEY=... 후 실행하세요.")
BASE = "http://apis.data.go.kr/1613000"
ENDPOINTS = {
    "trade": f"{BASE}/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev",   # 매매 상세
    "rent":  f"{BASE}/RTMSDataSvcAptRent/getRTMSDataSvcAptRent",          # 전월세
}
DISTRICTS = {"11680": "강남구", "11350": "노원구"}
MONTHS = ["202501", "202502", "202503", "202601", "202602", "202603"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(OUT, exist_ok=True)

def fetch_all(kind, lawd, ymd):
    rows, page = [], 1
    while True:
        params = {"serviceKey": KEY, "LAWD_CD": lawd, "DEAL_YMD": ymd,
                  "pageNo": str(page), "numOfRows": "1000"}
        for attempt in range(3):
            try:
                r = requests.get(ENDPOINTS[kind], params=params, timeout=40)
                root = ET.fromstring(r.text)
                break
            except Exception as e:
                if attempt == 2:
                    print(f"  !! FAIL {kind} {lawd} {ymd} p{page}: {e}")
                    return rows
                time.sleep(2)
        code = root.findtext(".//resultCode")
        if code not in ("000", "00"):
            print(f"  !! resultCode={code} msg={root.findtext('.//resultMsg')}")
            return rows
        items = root.findall(".//item")
        if not items:
            break
        for it in items:
            rows.append({c.tag: (c.text or "").strip() for c in it})
        total = root.findtext(".//totalCount")
        total = int(total) if total and total.isdigit() else len(rows)
        if len(rows) >= total or len(items) < 1000:
            break
        page += 1
        time.sleep(0.2)
    return rows

def main():
    summary = {}
    for kind in ("trade", "rent"):
        for lawd, gu in DISTRICTS.items():
            for ymd in MONTHS:
                rows = fetch_all(kind, lawd, ymd)
                for x in rows:
                    x["_gu"] = gu; x["_lawd"] = lawd; x["_ymd"] = ymd; x["_kind"] = kind
                key = f"{kind}_{lawd}_{ymd}"
                summary[key] = len(rows)
                print(f"{kind:5s} {gu} {ymd}: {len(rows):4d}건")
                # append to combined files
                path = os.path.join(OUT, f"{kind}.json")
                allrows = []
                if os.path.exists(path):
                    with open(path) as f: allrows = json.load(f)
                allrows.extend(rows)
                with open(path, "w") as f: json.dump(allrows, f, ensure_ascii=False)
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("\n=== 수집 완료 ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    # clean previous combined files
    for k in ("trade", "rent"):
        p = os.path.join(OUT, f"{k}.json")
        if os.path.exists(p): os.remove(p)
    main()
