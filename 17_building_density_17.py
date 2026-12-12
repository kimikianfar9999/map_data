"""Building footprint density in region 17.

Uses OSM building footprints from data/raw_buildings.jsonl. Computes footprint
coverage, building count, average footprint and estimated floor area per
neighbourhood. OSM building coverage is incomplete, so values are lower bounds.
Output: out/region17_building_density.csv, out/building_density_stats.json
"""
import csv
import json
import math
from collections import Counter

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import Point, Polygon, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
pop_rows = list(csv.DictReader(open("out/region17_population.csv", encoding="utf-8-sig")))
POP = {r["neighbourhood"]: int(r["population"]) for r in pop_rows}
buildings = [json.loads(l) for l in open("data/raw_buildings.jsonl")]

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

area_km2 = {}
nb_polys = []
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    if not g.is_valid:
        g = g.buffer(0)
    gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
    area_km2[p["name"]] = gm.area / 1e6
    nb_polys.append((p["name"], g))

def nb_of(lon, lat):
    pt = Point(lon, lat)
    for name, g in nb_polys:
        if g.contains(pt):
            return name
    return ""

count = Counter()
footprint = Counter()
levels_sum = Counter()
levels_known = Counter()
outside = 0

for b in buildings:
    coords = b.get("__coords") or []
    if len(coords) < 3:
        continue
    try:
        g = Polygon(coords)
    except Exception:
        continue
    if not g.is_valid:
        g = g.buffer(0)
    if g.is_empty:
        continue
    c = g.centroid
    nb = nb_of(c.x, c.y)
    if not nb:
        outside += 1
        continue
    area_m2 = b.get("__area_m2")
    if not area_m2:
        gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
        area_m2 = gm.area
    area_m2 = float(area_m2)
    count[nb] += 1
    footprint[nb] += area_m2
    lv = b.get("building:levels")
    try:
        lv = float(lv)
        if lv <= 0:
            lv = 1.0
        levels_sum[nb] += area_m2 * lv
        levels_known[nb] += 1
    except (TypeError, ValueError):
        levels_sum[nb] += area_m2
        lv = 1.0

records = []
for nb, ak in area_km2.items():
    fp = footprint[nb]
    pop = POP.get(nb, 0)
    records.append({
        "neighbourhood": nb,
        "area_km2": round(ak, 2),
        "population": pop,
        "building_count": count[nb],
        "footprint_m2": round(fp),
        "coverage_pct": round(fp / (ak * 1_000_000) * 100, 1) if ak else 0,
        "avg_footprint_m2": round(fp / count[nb]) if count[nb] else 0,
        "footprint_m2_per_person": round(fp / pop, 1) if pop else 0,
        "estimated_floor_area_m2": round(levels_sum[nb]),
        "levels_known_count": levels_known[nb],
    })

records.sort(key=lambda r: -r["coverage_pct"])
with open("out/region17_building_density.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
    w.writeheader()
    for r in records:
        w.writerow(r)

stats = {
    "buildings_total": len(buildings),
    "buildings_assigned": sum(count.values()),
    "buildings_outside_neighbourhoods": outside,
    "note": "OSM building footprints are incomplete; coverage is a lower bound.",
    "highest_coverage": records[:5],
    "lowest_coverage": records[-5:],
}
json.dump(stats, open("out/building_density_stats.json", "w"), ensure_ascii=False, indent=1)

print("buildings assigned:", sum(count.values()), "outside:", outside)
for r in records:
    print(f"  {r['neighbourhood']}: {r['building_count']} bld, {r['coverage_pct']}% coverage, "
          f"{r['avg_footprint_m2']} m2 avg")
