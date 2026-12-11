"""Walkability index for region 17 neighbourhoods.

Components (each normalised 0..1 across neighbourhoods):
- pedestrian network length per km2 (from out/region17_walk.geojson)
- pedestrian intersection density per km2 (shared endpoints of walk ways)
- service proximity (share of neighbourhood area within 400 m of a key service,
  from out/access.json any_pct_400)

Index = 0.4*walk_len + 0.3*intersections + 0.3*service_proximity
Output: out/region17_walkability.csv, out/walkability_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import shape, LineString, MultiLineString

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
walk_fc = json.load(open("out/region17_walk.geojson"))
access = json.load(open("out/access.json"))

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

# neighbourhood area in km2
area_km2 = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    if not g.is_valid:
        g = g.buffer(0)
    gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
    area_km2[p["name"]] = gm.area / 1e6

access_by = {r["area"]: r for r in access["rows"]}

# walk length + endpoints per neighbourhood
walk_km = Counter()
endpoints = defaultdict(list)  # neighbourhood -> list of (x,y) rounded
for f in walk_fc["features"]:
    p = f["properties"]
    nb = p.get("neighbourhood") or ""
    g = f["geometry"]
    geom = None
    try:
        if g["type"] == "LineString":
            geom = LineString(g["coordinates"])
        elif g["type"] == "MultiLineString":
            geom = MultiLineString(g["coordinates"])
    except Exception:
        continue
    if geom is None or geom.is_empty:
        continue
    # length in metres
    lines = [geom] if geom.geom_type == "LineString" else list(geom.geoms)
    for ln in lines:
        xy = list(ln.coords)
        seg_len = 0.0
        for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
            seg_len += math.hypot((x2 - x1) * MX, (y2 - y1) * MY)
        walk_km[nb] += seg_len / 1000.0
        if len(xy) >= 2:
            a = (round(xy[0][0], 6), round(xy[0][1], 6))
            b = (round(xy[-1][0], 6), round(xy[-1][1], 6))
            endpoints[nb].append(a)
            endpoints[nb].append(b)

# intersection count = endpoints shared by >=2 walk ways
records = []
for nb, ak in area_km2.items():
    # count shared endpoints
    c = Counter(endpoints.get(nb, []))
    intersections = sum(1 for pt, n in c.items() if n >= 2)
    wk = walk_km.get(nb, 0.0)
    walk_density = wk / ak if ak else 0
    inter_density = intersections / ak if ak else 0
    a = access_by.get(nb, {})
    try:
        svc_prox = float(a.get("any_pct_400", 0) or 0)
    except (TypeError, ValueError):
        svc_prox = 0.0
    records.append({
        "neighbourhood": nb,
        "area_km2": round(ak, 2),
        "walk_km": round(wk, 2),
        "walk_km_per_km2": round(walk_density, 2),
        "intersections": intersections,
        "intersections_per_km2": round(inter_density, 1),
        "service_proximity_pct_400": svc_prox,
    })

# min-max normalise
def norm(vals):
    lo, hi = min(vals), max(vals)
    if hi == lo:
        return [0.5] * len(vals)
    return [(v - lo) / (hi - lo) for v in vals]

wl = norm([r["walk_km_per_km2"] for r in records])
il = norm([r["intersections_per_km2"] for r in records])
sl = norm([r["service_proximity_pct_400"] for r in records])
for i, r in enumerate(records):
    r["walk_norm"] = round(wl[i], 3)
    r["intersections_norm"] = round(il[i], 3)
    r["service_norm"] = round(sl[i], 3)
    r["walkability_index"] = round(0.4 * wl[i] + 0.3 * il[i] + 0.3 * sl[i], 3)

records.sort(key=lambda r: -r["walkability_index"])

cols = list(records[0].keys())
with open("out/region17_walkability.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in records:
        w.writerow(r)

stats = {
    "neighbourhoods": len(records),
    "weights": {"walk_km_per_km2": 0.4, "intersections_per_km2": 0.3,
                "service_proximity_pct_400": 0.3},
    "highest": records[:5],
    "lowest": records[-5:],
}
json.dump(stats, open("out/walkability_stats.json", "w"), ensure_ascii=False, indent=1)

print("Walkability index (highest first):")
for r in records:
    print(f"  {r['neighbourhood']}: idx={r['walkability_index']} walk={r['walk_km_per_km2']}km/km2 "
          f"inter={r['intersections_per_km2']}/km2 svc={r['service_proximity_pct_400']}%")
