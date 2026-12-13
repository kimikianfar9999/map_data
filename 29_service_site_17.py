"""Where to put a new school, bakery, pharmacy or park in region 17.

For each service type the script:
1. spreads the municipal population of every neighbourhood over a 50 m grid,
2. marks grid cells that are farther than 400 m from the nearest existing
   service of that type (straight line, same rule as 13_gap_17.py),
3. tests 100 m candidate sites and scores each by the uncovered population
   within 400 m,
4. keeps the best sites that are at least 300 m apart.

Inputs: out/region17_pois.csv, out/region17_population.csv, data/areas_17.geojson,
data/boundary_17.wkt, out/region17_streets.csv
Outputs: out/region17_site_candidates.csv, out/region17_site_candidates.geojson,
out/site_candidates_stats.json
"""
import csv
import json
import math

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import Point, Polygon, shape
from shapely.strtree import STRtree

DISTRICT = wkt.loads(open("data/boundary_17.wkt").read())
LAT0 = DISTRICT.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
RADIUS = 400.0
CELL = 50.0          # demand grid
CAND = 100.0         # candidate grid
MIN_SEP = 300.0      # keep top sites apart
TOP_N = 10

TYPES = [("school", "مدرسه"), ("bakery", "نانوایی"),
         ("pharmacy", "داروخانه"), ("park", "پارک")]

areas_fc = json.load(open("data/areas_17.geojson"))
pop_rows = list(csv.DictReader(open("out/region17_population.csv", encoding="utf-8-sig")))
POP = {r["neighbourhood"]: int(r["population"]) for r in pop_rows}
pois = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
streets = list(csv.DictReader(open("out/region17_streets.csv", encoding="utf-8-sig")))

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


def nb_of(x, y):
    pt = Point(x, y)
    for name, g in nb_polys:
        if g.contains(pt):
            return name
    return ""


def dist_m(a_lon, a_lat, b_lon, b_lat):
    dx = (a_lon - b_lon) * MX
    dy = (a_lat - b_lat) * MY
    return math.hypot(dx, dy)


# demand grid: population per 50 m cell
minx, miny, maxx, maxy = DISTRICT.bounds
dx_cell = CELL / MX
dy_cell = CELL / MY
cells = []
y = miny
while y <= maxy:
    x = minx
    while x <= maxx:
        if DISTRICT.contains(Point(x, y)):
            nb = nb_of(x, y)
            if nb:
                share = (CELL * CELL) / area_m2[nb]
                cells.append({"lon": x, "lat": y, "nb": nb,
                              "pop": POP.get(nb, 0) * share})
        x += dx_cell
    y += dy_cell
print("demand cells:", len(cells), "| population in grid:", round(sum(c["pop"] for c in cells)))

# candidate sites on a 100 m grid, with feasibility flags
street_pts = [(float(s["lon"]), float(s["lat"])) for s in streets
              if s.get("lat") and s.get("lon")]
public_types = {"park", "place_of_worship", "school", "clinic", "hospital", "university"}
public_pts = [(float(p["lon"]), float(p["lat"])) for p in pois
              if p["category_raw"] in public_types and p.get("lat")]
candidates = []
# a site on an existing building is not a free site: use the Overture footprints
built = []
for line in open("data/overture_buildings_17.jsonl", encoding="utf-8"):
    coords = json.loads(line).get("__coords") or []
    if len(coords) >= 3:
        g = Polygon(coords)
        if not g.is_valid:
            g = g.buffer(0)
        if not g.is_empty:
            built.append(g)
built_tree = STRtree(built) if built else None

x = minx
while x <= maxx:
    y = miny
    while y <= maxy:
        if DISTRICT.contains(Point(x, y)):
            pt = Point(x, y)
            free = True
            if built_tree is not None:
                free = not any(built[int(i)].contains(pt) for i in built_tree.query(pt))
            if free:
                candidates.append({"lon": x, "lat": y})
        y += dy_cell * 2
    x += dx_cell * 2
print("candidate sites (not on a building):", len(candidates), "of built footprints:", len(built))

results = []
for raw, label in TYPES:
    pts = [(float(p["lon"]), float(p["lat"])) for p in pois
           if p["category_raw"] == raw and p.get("lat")]
    # distance from each cell to the nearest existing service
    uncovered = []
    for c in cells:
        if not pts:
            uncovered.append(c)
            continue
        d = min(dist_m(c["lon"], c["lat"], plon, plat) for plon, plat in pts)
        if d > RADIUS:
            uncovered.append(c)
    uncov_pop = sum(c["pop"] for c in uncovered)
    scored = []
    for cand in candidates:
        if pts and min(dist_m(cand["lon"], cand["lat"], plon, plat) for plon, plat in pts) < 100:
            continue
        served = sum(c["pop"] for c in uncovered
                     if dist_m(cand["lon"], cand["lat"], c["lon"], c["lat"]) <= RADIUS)
        if served <= 0:
            continue
        street_near = bool(street_pts) and min(
            dist_m(cand["lon"], cand["lat"], slon, slat) for slon, slat in street_pts) <= 60
        public_near = bool(public_pts) and min(
            dist_m(cand["lon"], cand["lat"], plon, plat) for plon, plat in public_pts) <= 100
        scored.append({"service": label, "category": raw, "lon": round(cand["lon"], 6),
                       "lat": round(cand["lat"], 6), "neighbourhood": nb_of(cand["lon"], cand["lat"]),
                       "uncovered_population_served": round(served),
                       "share_of_uncovered_pct": round(served / uncov_pop * 100, 1) if uncov_pop else 0,
                       "existing_services": len(pts),
                       "near_street": "بله" if street_near else "خیر",
                       "near_public_facility": "بله" if public_near else "خیر"})
    scored.sort(key=lambda r: -r["uncovered_population_served"])
    chosen = []
    for r in scored:
        if any(dist_m(r["lon"], r["lat"], c["lon"], c["lat"]) < MIN_SEP for c in chosen):
            continue
        chosen.append(r)
        if len(chosen) >= TOP_N:
            break
    results.extend(chosen)
    print(f"{label} ({raw}): {len(pts)} services, uncovered population {round(uncov_pop)}, "
          f"best site serves {chosen[0]['uncovered_population_served']}")

cols = ["service", "neighbourhood", "uncovered_population_served", "share_of_uncovered_pct",
        "existing_services", "near_street", "near_public_facility", "lat", "lon", "category"]
with open("out/region17_site_candidates.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in results:
        w.writerow(r)

features = [{"type": "Feature",
             "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
             "properties": {k: r[k] for k in cols if k not in ("lat", "lon")}}
            for r in results]
json.dump({"type": "FeatureCollection", "features": features},
          open("out/region17_site_candidates.geojson", "w"), ensure_ascii=False)

by_type = {}
for r in results:
    by_type.setdefault(r["category"], []).append(r)
stats = {
    "method": "جمعیت هر محله روی شبکهٔ ۵۰ متری پخش شد. خانه‌ای که بیش از ۴۰۰ متر از نزدیک‌ترین خدمت فاصله دارد، «بی‌پوشش» است. هر نقطهٔ نامزد (شبکهٔ ۱۰۰ متری) با جمعیت بی‌پوششی که در ۴۰۰ متر آن می‌افتد امتیاز گرفت. نقطه‌های انتخابی حداقل ۳۰۰ متر از هم فاصله دارند.",
    "radius_m": RADIUS,
    "demand_cells": len(cells),
    "candidates_tested": len(candidates),
    "top_sites_per_type": TOP_N,
    "by_type": {k: {"existing_services": v[0]["existing_services"],
                    "best_site": v[0]} for k, v in by_type.items()},
    "limits": "فاصله خط مستقیم است، نه مسیر پیاده. نقطه‌های نامزد فقط جای پیشنهادی‌اند و مالکیت زمین بررسی نشده است.",
}
json.dump(stats, open("out/site_candidates_stats.json", "w"), ensure_ascii=False, indent=1)

print("\nBest site per service:")
for k, v in by_type.items():
    b = v[0]
    print(f"  {b['service']} in {b['neighbourhood']}: serves {b['uncovered_population_served']} "
          f"people ({b['share_of_uncovered_pct']}% of uncovered)")
