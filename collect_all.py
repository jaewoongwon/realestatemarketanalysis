#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""서울 25개 자치구 매매 상세(15126468) 수집 — 25Q1·26Q1. 산출: data/trade_all.json"""
import requests, json, time, os
import xml.etree.ElementTree as ET

# 공공데이터포털 인증키는 환경변수로 주입한다 (저장소에 키를 커밋하지 않음)
#   export DATA_GO_KR_KEY="<발급받은 Decoding 키>"
KEY = os.environ.get("DATA_GO_KR_KEY", "")
if not KEY:
    raise SystemExit("환경변수 DATA_GO_KR_KEY 가 설정되지 않았습니다. export DATA_GO_KR_KEY=... 후 실행하세요.")
URL = "http://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
# 서울 25개 자치구 법정동 시군구 코드(5자리)
GU = {
 "11110":"종로구","11140":"중구","11170":"용산구","11200":"성동구","11215":"광진구",
 "11230":"동대문구","11260":"중랑구","11290":"성북구","11305":"강북구","11320":"도봉구",
 "11350":"노원구","11380":"은평구","11410":"서대문구","11440":"마포구","11470":"양천구",
 "11500":"강서구","11530":"구로구","11545":"금천구","11560":"영등포구","11590":"동작구",
 "11620":"관악구","11650":"서초구","11680":"강남구","11710":"송파구","11740":"강동구",
}
MONTHS = ["202501","202502","202503","202601","202602","202603"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

def fetch_all(lawd, ymd):
    rows, page = [], 1
    while True:
        p = {"serviceKey":KEY,"LAWD_CD":lawd,"DEAL_YMD":ymd,"pageNo":str(page),"numOfRows":"1000"}
        for att in range(3):
            try:
                r = requests.get(URL, params=p, timeout=40); root = ET.fromstring(r.text); break
            except Exception as e:
                if att==2: print(f"  !! {lawd} {ymd} p{page}: {e}"); return rows
                time.sleep(2)
        if root.findtext(".//resultCode") not in ("000","00"):
            print(f"  !! {lawd} {ymd} code={root.findtext('.//resultCode')}"); return rows
        items = root.findall(".//item")
        if not items: break
        for it in items: rows.append({c.tag:(c.text or "").strip() for c in it})
        if len(items) < 1000: break
        page += 1; time.sleep(0.15)
    return rows

def main():
    allrows = []
    for lawd, gu in GU.items():
        gtot = 0
        for ymd in MONTHS:
            rows = fetch_all(lawd, ymd)
            for x in rows: x["_gu"]=gu; x["_lawd"]=lawd; x["_ymd"]=ymd
            allrows += rows; gtot += len(rows)
        print(f"{gu}({lawd}): {gtot}건")
    with open(os.path.join(OUT,"trade_all.json"),"w") as f:
        json.dump(allrows, f, ensure_ascii=False)
    print("총", len(allrows), "건 →", os.path.join(OUT,"trade_all.json"))

if __name__=="__main__":
    main()
