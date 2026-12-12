"""Building-level population estimate for region 17.

Neighbourhood population (data.tehran.ir, ~1395) is spread over the building
footprints that OSM has inside the neighbourhood. Weight of a building is
footprint area x floors (2 floors when the level tag is missing).
This is an estimate, not a census: OSM has few footprints in this district, so the
script also reports how much of each neighbourhood area is covered.
Output: out/region17_building_population.geojson, out/region17_building_population.csv,
out/region17_building_population_stats.json
"""
import csv
import json
import math
from collections import defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import Point, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
bld_fc = json.load(open("out/region17_buildings.geojson"))
pc_rows = list(csv.DictReader(open("out/region17_percapita.csv", encoding="utf-8-sig")))

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
DEFAULT_FLOORS = 2.0

POP = {r["neighbourhood"]: int(r["population"]) for r in pc_rows}

nb_polys = {}
nb_area = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    nb_polys[p["name"]] = g
    nb_area[p["name"]] = scale(g, xfact=MX, yfact=MY, origin=(0, 0)).area / 1e6

buildings = []
for f in bld_fc["features"]:
    p = f["properties"]
    g = shape(f["geometry"])
    gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
    area = float(p.get("area_m2") or 0) or gm.area
    try:
        floors = float(p.get("levels") or 0) or DEFAULT_FLOORS
    except (TypeError, ValueError):
        floors = DEFAULT_FLOORS
    floors = min(floors, 30.0)
    nb = p.get("neighbourhood") or ""
    if not nb:
        pt = g.representative_point()
        for name, pg in nb_polys.items():
            if pg.contains(pt):
                nb = name
                break
    buildings.append({
        "osm_id": p.get("osm_id", ""),
        "name": p.get("name", ""),
        "neighbourhood": nb,
        "area_m2": round(area, 1),
        "levels": floors,
        "geometry": g,
        "floor_area": area * floors,
    })

weight_sum = defaultdict(float)
for b in buildings:
    weight_sum[b["neighbourhood"]] += b["floor_area"]

for b in buildings:
    ws = weight_sum.get(b["neighbourhood"], 0.0)
    pop = POP.get(b["neighbourhood"], 0)
    est = pop * b["floor_area"] / ws if ws else 0.0
    b["population_estimate"] = round(est, 1)
    b["band"] = ("۰ نفر" if est < 1 else "۱ تا ۵ نفر" if est < 5 else
                 "۵ تا ۲۰ نفر" if est < 20 else "بیش از ۲۰ نفر")

for b in buildings:
    b["geometry"] = b["geometry"]

feats = [{"type": "Feature",
          "geometry": {"type": "Polygon", "coordinates": [list(map(list, b["geometry"].exterior.coords))]},
          "properties": {k: v for k, v in b.items() if k != "geometry"}}
         for b in buildings]
json.dump({"type": "FeatureCollection", "features": feats},
          open("out/region17_building_population.geojson", "w"), ensure_ascii=False)

with open("out/region17_building_population.csv", "w", newline="", encoding="utf-8-sig") as fh:
    cols = ["osm_id", "name", "neighbourhood", "area_m2", "levels", "floor_area",
            "population_estimate", "band"]
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for b in sorted(buildings, key=lambda b: -b["population_estimate"]):
        w.writerow(b)

# neighbourhood summary
nb_rows = []
footprint = defaultdict(float)
floors_area = defaultdict(float)
est_sum = defaultdict(float)
count = defaultdict(int)
for b in buildings:
    nb = b["neighbourhood"]
    footprint[nb] += b["area_m2"]
    floors_area[nb] += b["floor_area"]
    est_sum[nb] += b["population_estimate"]
    count[nb] += 1

for nb in sorted(POP, key=lambda n: -POP[n]):
    a = nb_area.get(nb, 0)
    fp = footprint.get(nb, 0)
    nb_rows.append({
        "neighbourhood": nb,
        "population": POP[nb],
        "buildings_mapped": count.get(nb, 0),
        "footprint_m2": round(fp),
        "footprint_coverage_pct": round(fp / (a * 1e6) * 100, 2) if a else 0,
        "floor_area_m2": round(floors_area.get(nb, 0)),
        "population_estimate_sum": round(est_sum.get(nb, 0)),
        "population_not_distributed": POP[nb] - round(est_sum.get(nb, 0)),
    })

with open("out/region17_building_population_neighbourhoods.csv", "w", newline="",
          encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(nb_rows[0].keys()))
    w.writeheader()
    for r in nb_rows:
        w.writerow(r)

total_fp = sum(footprint.values())
total_area = sum(nb_area.values())
stats = {
    "method": "جمعیت محله روی قطعه‌های ساختمان OSM پخش شده است؛ وزن = مساحت × تعداد طبقه (پیش‌فرض ۲)",
    "buildings": len(buildings),
    "neighbourhoods": len(POP),
    "district_km2": round(total_area, 2),
    "mapped_footprint_km2": round(total_fp / 1e6, 3),
    "footprint_coverage_pct": round(total_fp / (total_area * 1e6) * 100, 2) if total_area else 0,
    "population_covered": round(sum(est_sum.values())),
    "population_not_distributed": round(sum(POP.values()) - sum(est_sum.values())),
    "mean_population_per_building": round(sum(est_sum.values()) / len(buildings), 1) if buildings else 0,
    "band_counts": dict(sorted(((k, sum(1 for b in buildings if b["band"] == k))
                                for k in {b["band"] for b in buildings}), key=lambda kv: kv[0])),
    "top_buildings": sorted(({k: b[k] for k in ("osm_id", "name", "neighbourhood", "area_m2",
                                                "levels", "population_estimate")}
                             for b in buildings), key=lambda b: -b["population_estimate"])[:10],
    "neighbourhoods_summary": nb_rows,
    "limits": "پوشش قطعه‌های ساختمان در OSM کم است؛ برآورد فقط برای ساختمان‌های نقشه‌شده معتبر است.",
}
json.dump(stats, open("out/region17_building_population_stats.json", "w"),
          ensure_ascii=False, indent=1)

print("buildings:", len(buildings), "footprint coverage:", stats["footprint_coverage_pct"], "%")
print("population spread:", stats["population_covered"], "of", sum(POP.values()))
for r in nb_rows[:5]:
    print(f"  {r['neighbourhood']}: {r['buildings_mapped']} bld, "
          f"{r['footprint_coverage_pct']}% area, {r['population_not_distributed']} people without footprint")
