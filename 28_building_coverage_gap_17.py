"""Building footprint coverage gap in region 17: OSM against Overture Maps.

OSM maps only a small part of the buildings in region 17. Overture Maps
(release 2026-11-18.0, downloaded by 27_fetch_overture_buildings_17.py) is an
independent, much denser footprint set. This script compares the two and reports,
per neighbourhood:
- how much of the built footprint OSM covers,
- how many buildings OSM misses,
- the floor area and population capacity that the missing buildings add,
  with the same rule as 23_building_population_17.py
  (floor area = footprint x levels, default 4.08 levels; 30 m2 per person).

Output:
  out/region17_building_coverage_gap.csv
  out/building_coverage_gap_stats.json
"""
import csv
import json
import math
from collections import Counter

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import Polygon, Point, shape
from shapely.strtree import STRtree

LAT0 = wkt.loads(open("data/boundary_17.wkt").read()).centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
M2_PER_PERSON = 30.0
# mean floors implied by the municipal population on the built footprint
# (population x 30 m2 / built footprint). Computed below and reused everywhere.
DEFAULT_LEVELS = 4.08

areas_fc = json.load(open("data/areas_17.geojson"))
pop_rows = list(csv.DictReader(open("out/region17_population.csv", encoding="utf-8-sig")))
POP = {r["neighbourhood"]: int(r["population"]) for r in pop_rows}

nb_polys = []
area_m2 = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    if not g.is_valid:
        g = g.buffer(0)
    nb_polys.append((p["name"], g))
    area_m2[p["name"]] = scale(g, xfact=MX, yfact=MY, origin=(0, 0)).area


def build_polys(path):
    out = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        coords = r.get("__coords") or []
        if len(coords) < 3:
            continue
        try:
            g = Polygon(coords)
        except Exception:
            continue
        if not g.is_valid:
            g = g.buffer(0)
        if g.is_empty or g.geom_type != "Polygon":
            continue
        a = r.get("__area_m2")
        if not a:
            a = scale(g, xfact=MX, yfact=MY, origin=(0, 0)).area
        levels = None
        if r.get("num_floors"):
            levels = float(r["num_floors"])
        elif r.get("height"):
            levels = max(1.0, float(r["height"]) / 3.0)
        out.append({"geom": g, "area": float(a), "levels": levels, "id": r.get("__osm")})
    return out


osm = build_polys("data/raw_buildings.jsonl")
ovr = build_polys("data/overture_buildings_17.jsonl")
print("OSM footprints:", len(osm), "| Overture footprints:", len(ovr))

poly = wkt.loads(open("data/boundary_17.wkt").read())
minx, miny, maxx, maxy = poly.bounds


def nb_of(g):
    c = g.centroid
    if not (minx <= c.x <= maxx and miny <= c.y <= maxy):
        return ""
    for name, p in nb_polys:
        if p.contains(c):
            return name
    return ""


# keep only footprints inside the district
osm = [b for b in osm if poly.intersects(b["geom"])]
ovr = [b for b in ovr if poly.contains(b["geom"].centroid)]

# match Overture footprints to OSM footprints
tree = STRtree([b["geom"] for b in osm])
osm_matched = set()
ovr_matched = 0
for b in ovr:
    hit = False
    for idx in tree.query(b["geom"]):
        inter = b["geom"].intersection(osm[idx]["geom"]).area
        if b["geom"].area and inter / b["geom"].area >= 0.5:
            hit = True
            osm_matched.add(idx)
    if hit:
        ovr_matched += 1

stats_nb = {name: {"osm_count": 0, "osm_area": 0.0, "ov_count": 0, "ov_area": 0.0,
                   "ov_missing_count": 0, "ov_missing_area": 0.0, "osm_only_count": 0,
                   "levels_known": 0}
            for name, _ in nb_polys}

for i, b in enumerate(osm):
    nb = nb_of(b["geom"])
    if not nb:
        continue
    s = stats_nb[nb]
    s["osm_count"] += 1
    s["osm_area"] += b["area"]
    if i not in osm_matched:
        s["osm_only_count"] += 1

for b in ovr:
    nb = nb_of(b["geom"])
    if not nb:
        continue
    s = stats_nb[nb]
    s["ov_count"] += 1
    s["ov_area"] += b["area"]
    if b["levels"]:
        s["levels_known"] += 1
    # a footprint is missing from OSM when no OSM polygon covers half of it
    covered = False
    for idx in tree.query(b["geom"]):
        inter = b["geom"].intersection(osm[idx]["geom"]).area
        if b["geom"].area and inter / b["geom"].area >= 0.5:
            covered = True
            break
    if not covered:
        s["ov_missing_count"] += 1
        s["ov_missing_area"] += b["area"]

records = []
for nb, _ in nb_polys:
    s = stats_nb[nb]
    pop = POP.get(nb, 0)
    ov_area = s["ov_area"]
    coverage = s["osm_area"] / ov_area * 100 if ov_area else 0.0
    # capacity of the full footprint set with 4.08 levels and 30 m2 per person
    full_capacity = ov_area * DEFAULT_LEVELS / M2_PER_PERSON
    missing_capacity = s["ov_missing_area"] * DEFAULT_LEVELS / M2_PER_PERSON
    records.append({
        "neighbourhood": nb,
        "area_km2": round(area_m2[nb] / 1e6, 2),
        "population": pop,
        "osm_buildings": s["osm_count"],
        "overture_buildings": s["ov_count"],
        "buildings_missing_in_osm": s["ov_missing_count"],
        "osm_footprint_m2": round(s["osm_area"]),
        "overture_footprint_m2": round(ov_area),
        "osm_coverage_of_footprint_pct": round(coverage, 1),
        "built_area_pct_of_land": round(ov_area / area_m2[nb] * 100, 1) if area_m2[nb] else 0,
        "levels_known_overture": s["levels_known"],
        "capacity_all_buildings": round(full_capacity),
        "capacity_missing_buildings": round(missing_capacity),
        "population_over_capacity_pct": round(pop / full_capacity * 100) if full_capacity else 0,
        "implied_mean_levels": round(pop * M2_PER_PERSON / ov_area, 1) if ov_area else 0,
        "building_gap_score": round((100 - coverage) * 0.6 + (100 - min(300, pop / full_capacity * 100 if full_capacity else 300)) * 0.4, 1),
    })

records.sort(key=lambda r: -r["building_gap_score"])
cols = list(records[0].keys())
with open("out/region17_building_coverage_gap.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in records:
        w.writerow(r)

tot_osm = sum(b["area"] for b in osm)
tot_ov = sum(b["area"] for b in ovr)
district_area = sum(area_m2.values())
stats = {
    "method": "قطعه‌های ساختمان OSM با مجموعهٔ Overture Maps مقایسه شد. هر قطعهٔ Overture که کمتر از نیمی از مساحت آن با قطعهٔ OSM پوشیده شده باشد، «غایب در OSM» شمرده می‌شود. ظرفیت جمعیت = زیربنا × ۴٫۰۸ طبقه ÷ ۳۰ مترمربع. عدد ۴٫۰۸ میانگین طبقهٔ لازم برای جمعیت شهرداری روی همین زیربناست.",
    "source": "Overture Maps release 2026-11-18.0 (theme=buildings)",
    "district_area_km2": round(district_area / 1e6, 2),
    "osm_buildings_in_district": len(osm),
    "overture_buildings_in_district": len(ovr),
    "overture_matched_to_osm": ovr_matched,
    "overture_only_buildings": len(ovr) - ovr_matched,
    "osm_only_buildings": len(osm) - len(osm_matched),
    "osm_footprint_km2": round(tot_osm / 1e6, 3),
    "overture_footprint_km2": round(tot_ov / 1e6, 3),
    "osm_share_of_built_footprint_pct": round(tot_osm / tot_ov * 100, 1) if tot_ov else 0,
    "built_area_pct_of_district": round(tot_ov / district_area * 100, 1) if district_area else 0,
    "overture_levels_known_pct": round(sum(1 for b in ovr if b["levels"]) / len(ovr) * 100, 1) if ovr else 0,
    "capacity_all_buildings": round(tot_ov * DEFAULT_LEVELS / M2_PER_PERSON),
    "municipal_population": sum(POP.values()),
    "worst_neighbourhoods": records[:5],
}
stats["capacity_vs_population_pct"] = round(stats["capacity_all_buildings"] / stats["municipal_population"] * 100)
# mean number of floors that the municipal population needs, at 30 m2 per person
stats["implied_mean_levels_district"] = round(
    stats["municipal_population"] * M2_PER_PERSON / tot_ov, 2) if tot_ov else 0
json.dump(stats, open("out/building_coverage_gap_stats.json", "w"), ensure_ascii=False, indent=1)

print(f"OSM in district: {len(osm)} | Overture: {len(ovr)} | matched: {ovr_matched}")
print(f"OSM covers {stats['osm_share_of_built_footprint_pct']}% of built footprint")
print(f"built area {stats['built_area_pct_of_district']}% of district")
print(f"capacity (4.08 levels, 30 m2/person): {stats['capacity_all_buildings']} vs population {stats['municipal_population']}")
print("implied mean floors:", stats["implied_mean_levels_district"])
print("\nWorst neighbourhoods by coverage:")
for r in records[:6]:
    print(f"  {r['neighbourhood']}: OSM {r['osm_buildings']} bld / Overture {r['overture_buildings']}, "
          f"coverage {r['osm_coverage_of_footprint_pct']}%, missing {r['buildings_missing_in_osm']}")
