#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""서울 자치구 GeoJSON → SVG path 투영 + 10.15 규제 카테고리 부여. 산출: data/mapdata.json"""
import json, math, os
BASE = os.path.dirname(os.path.abspath(__file__))
g = json.load(open(os.path.join(BASE, "data/seoul.geojson")))

# 강남4구(조기규제: 규제+토허 '25.3~), 나머지 21구(10.15 신규규제)
EARLY = {"강남구", "서초구", "송파구", "용산구"}
STUDY = {"강남구": -68.4, "노원구": 77.8}  # 매매 거래량 변화율(%)

# 1) 전 좌표 경계 계산 (equirectangular)
lons, lats = [], []
def walk(coords):
    for c in coords:
        if isinstance(c[0], (int, float)):
            lons.append(c[0]); lats.append(c[1])
        else:
            walk(c)
for f in g["features"]:
    walk(f["geometry"]["coordinates"])
lon0, lon1 = min(lons), max(lons)
lat0, lat1 = min(lats), max(lats)
latm = math.radians((lat0 + lat1) / 2)
kx = math.cos(latm)  # 경도 보정

W, H, PAD = 820, 560, 20
spanx = (lon1 - lon0) * kx
spany = (lat1 - lat0)
scale = min((W - 2*PAD)/spanx, (H - 2*PAD)/spany)
offx = (W - spanx*scale)/2
offy = (H - spany*scale)/2
def proj(lon, lat):
    x = offx + (lon - lon0) * kx * scale
    y = offy + (lat1 - lat) * scale  # y 뒤집기
    return round(x, 1), round(y, 1)

def ring_to_path(ring):
    pts = [proj(c[0], c[1]) for c in ring]
    d = "M" + " L".join(f"{x},{y}" for x, y in pts) + "Z"
    return d, pts

features = []
for f in g["features"]:
    name = f["properties"]["name"]
    geom = f["geometry"]
    polys = geom["coordinates"] if geom["type"] == "Polygon" else [r for poly in geom["coordinates"] for r in poly]
    path = ""
    allpts = []
    rings = geom["coordinates"] if geom["type"] == "Polygon" else [r for poly in geom["coordinates"] for r in poly]
    for ring in rings:
        d, pts = ring_to_path(ring)
        path += d
        allpts += pts
    # 라벨 위치 = 폴리곤 정점 평균(근사 중심)
    cx = round(sum(p[0] for p in allpts)/len(allpts), 1)
    cy = round(sum(p[1] for p in allpts)/len(allpts), 1)
    cat = "early" if name in EARLY else "new"
    features.append({"name": name, "path": path, "cx": cx, "cy": cy,
                     "cat": cat, "study": name in STUDY,
                     "chg": STUDY.get(name)})

out = {"w": W, "h": H, "features": features,
       "legend": {"early": "강남4구 — 조기규제(규제+토허 '25.3~)",
                  "new": "나머지 21구 — 10.15 신규규제(규제+토허 '25.10.20~)"}}
with open(os.path.join(BASE, "data/mapdata.json"), "w") as fp:
    json.dump(out, fp, ensure_ascii=False)
print("features:", len(features), "viewBox:", W, H)
print("강남:", next(x for x in features if x["name"]=="강남구")["cat"], "노원:", next(x for x in features if x["name"]=="노원구")["cat"])
print("bytes:", os.path.getsize(os.path.join(BASE,"data/mapdata.json")))
