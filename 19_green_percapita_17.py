"""Green space per capita in region 17.

Uses OSM green areas (leisure=park/garden/grass/playground, landuse=grass/forest/
recreation_ground/village_green) from data/raw_ways.jsonl and data/raw_relations.jsonl.
Areas come from __area_m2 where present, otherwise polygon coordinates.
Output: out/region17_green_percapita.csv, out/green_stats.json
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

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

nb_polys = []
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    nb_polys.append((p["name"], g if g.is_valid else g.buffer(0)))

def nb_of(lon, lat):
    pt = Point(lon, lat)
    for name, g in nb_polys:
        if g.contains(pt):
            return name
    return ""

GREEN_LEISURE = {"park", "garden", "grass", "playground"}
GREEN_LANDUSE = {"grass", "forest", "recreation_ground", "village_green"}

seen = set()
green_m2 = Counter()
green_count = Counter()
outside = 0

def add_area(osm_id, tags, lon, lat):
    global outside
    if not osm_id or osm_id in seen:
        return
    seen.add(osm_id)
    area = tags.get("__area_m2")
    try:
        area = float(area)
    except (TypeError, ValueError):
        coords = tags.get("__coords") or []
        if len(coords) < 3:
            return
        try:
            g = Polygon(coords)
            if not g.is_valid:
                g = g.buffer(0)
            gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
            area = gm.area
        except Exception:
            return
    if area <= 0:
        return
    nb = nb_of(lon, lat)
    if not nb:
        outside += 1
        return
    green_m2[nb] += area
    green_count[nb] += 1

for line in open("data/raw_ways.jsonl"):
    d = json.loads(line)
    if d.get("leisure") in GREEN_LEISURE or d.get("landuse") in GREEN_LANDUSE:
        try:
            lon, lat = float(d["__lon"]), float(d["__lat"])
        except (KeyError, TypeError, ValueError):
            continue
        add_area(d.get("__osm"), d, lon, lat)

for line in open("data/raw_relations.jsonl"):
    d = json.loads(line)
    if d.get("leisure") in GREEN_LEISURE or d.get("landuse") in GREEN_LANDUSE:
        try:
            lon, lat = float(d["__lon"]), float(d["__lat"])
        except (KeyError, TypeError, ValueError):
            continue
        add_area(d.get("__osm"), d, lon, lat)

records = []
for nb, pop in POP.items():
    gm2 = green_m2[nb]
    records.append({
        "neighbourhood": nb,
        "population": pop,
        "green_area_m2": round(gm2),
        "green_area_ha": round(gm2 / 10_000, 2),
        "green_m2_per_person": round(gm2 / pop, 1) if pop else 0,
        "green_sites": green_count[nb],
        "green_sites_per_1000": round(green_count[nb] / pop * 1000, 3) if pop else 0,
    })

records.sort(key=lambda r: -r["green_m2_per_person"])
with open("out/region17_green_percapita.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
    w.writeheader()
    for r in records:
        w.writerow(r)

total_pop = sum(POP.values())
total_green = sum(green_m2.values())
stats = {
    "green_sites": sum(green_count.values()),
    "green_area_m2": round(total_green),
    "total_population": total_pop,
    "district_green_m2_per_person": round(total_green / total_pop, 1) if total_pop else 0,
    "outside_neighbourhoods": outside,
    "highest": records[:5],
    "lowest": records[-5:],
    "note": "OSM green areas include parks, gardens, grass and playgrounds; coverage may be incomplete.",
}
json.dump(stats, open("out/green_stats.json", "w"), ensure_ascii=False, indent=1)

print("green sites:", sum(green_count.values()), "area m2:", round(total_green),
      "m2/person:", stats["district_green_m2_per_person"], "outside:", outside)
for r in records:
    print(f"  {r['neighbourhood']}: {r['green_m2_per_person']} m2/person, "
          f"{r['green_sites']} sites, {r['green_area_ha']} ha")
