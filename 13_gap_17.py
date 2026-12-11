"""Service gap analysis for region 17.

Combines:
- straight-line access coverage (400/800 m) from out/access.json
- service density from out/region17_heat.geojson
- neighbourhood areas from data/areas_17.geojson
- POI counts by group from out/region17_pois.csv

Output: out/region17_gap.csv, out/gap_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.geometry import shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
access = json.load(open("out/access.json"))
heat = json.load(open("out/region17_heat.geojson"))
rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))

SKIP_GROUPS = {"ساختمان و عارضه", "معابر و علائم ترافیکی", "سایر"}

# neighbourhood area in km2
area_km2 = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    if not g.is_valid:
        g = g.buffer(0)
    area_km2[p["name"]] = g.area * (111320 * math.cos(math.radians(poly.centroid.y))) * 110574 / 1e6
    # simpler: use shapely area in degrees -> approximate; replace below

# recompute area properly in metres
LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
from shapely.affinity import scale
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

# service counts by neighbourhood and group
svc_by_nb = defaultdict(lambda: Counter())
svc_total_by_nb = Counter()
for r in rows:
    if r["group"] in SKIP_GROUPS:
        continue
    nb = r["neighbourhood"] or "(نامشخص)"
    svc_by_nb[nb][r["group"]] += 1
    svc_total_by_nb[nb] += 1

# heat density by neighbourhood
heat_svc = Counter()
heat_cells = Counter()
heat_empty_cells = []
for f in heat["features"]:
    pr = f["properties"]
    nb = pr["neighbourhood"]
    heat_cells[nb] += 1
    heat_svc[nb] += pr["service_pois"]
# cells with zero service are not in geojson; load from stats? use grid recompute not needed.
# collect neighbourhoods
names = sorted(area_km2.keys())

# district medians
densities = [svc_total_by_nb[n] / area_km2[n] for n in names if area_km2[n] > 0]
med_density = sorted(densities)[len(densities) // 2]

records = []
for n in names:
    a = access_by.get(n, {})
    ak = area_km2[n]
    total = svc_total_by_nb.get(n, 0)
    density = total / ak if ak else 0
    groups = svc_by_nb.get(n, Counter())
    # coverage deficits (0..1)
    def pct(key):
        v = a.get(key)
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0
    s400 = pct("school_pct_400")
    p400 = pct("pharmacy_pct_400")
    pk400 = pct("park_pct_400")
    b400 = pct("bakery_pct_400")
    any400 = pct("any_pct_400")
    cov_deficit = ((100 - s400) + (100 - p400) + (100 - pk400) + (100 - b400) + (100 - any400)) / 500.0

    # absolute gaps: service types with zero count
    zero_types = []
    for key, label, raw in [("school", "مدرسه", "school"), ("pharmacy", "داروخانه", "pharmacy"),
                            ("park", "پارک", "park"), ("bakery", "نانوایی", "bakery")]:
        if int(a.get(f"{key}_count", 0) or 0) == 0:
            zero_types.append(label)
    # also check group-level zeros among main groups
    main_groups = ["سلامت و درمان", "آموزش", "فضای سبز و کاربری زمین", "خوراک و نوشیدنی"]
    zero_groups = [g for g in main_groups if groups.get(g, 0) == 0]

    density_deficit = max(0.0, (med_density - density) / med_density) if med_density else 0.0
    gap_score = round(cov_deficit * 40 + density_deficit * 30 + len(zero_types) * 5 + len(zero_groups) * 3, 1)

    records.append({
        "neighbourhood": n,
        "area_km2": round(ak, 2),
        "service_pois": total,
        "service_per_km2": round(density),
        "school_count": int(a.get("school_count", 0) or 0),
        "pharmacy_count": int(a.get("pharmacy_count", 0) or 0),
        "park_count": int(a.get("park_count", 0) or 0),
        "bakery_count": int(a.get("bakery_count", 0) or 0),
        "school_pct_400": s400,
        "pharmacy_pct_400": p400,
        "park_pct_400": pk400,
        "bakery_pct_400": b400,
        "any_pct_400": any400,
        "zero_types": "، ".join(zero_types) if zero_types else "-",
        "zero_groups": "، ".join(zero_groups) if zero_groups else "-",
        "gap_score": gap_score,
    })

records.sort(key=lambda r: -r["gap_score"])

# write csv
cols = list(records[0].keys())
with open("out/region17_gap.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in records:
        w.writerow(r)

# cold cells: per_km2 <= 25th percentile or zero service (not in heat geojson)
all_cell_vals = sorted(f["properties"]["per_km2"] for f in heat["features"])
q25 = all_cell_vals[len(all_cell_vals) // 4] if all_cell_vals else 0
cold_cells = [f["properties"] for f in heat["features"] if f["properties"]["per_km2"] <= q25]
cold_cells.sort(key=lambda p: p["per_km2"])

# group coverage summary
group_totals = Counter()
for r in rows:
    if r["group"] not in SKIP_GROUPS:
        group_totals[r["group"]] += 1

stats = {
    "neighbourhoods": len(records),
    "median_service_per_km2": round(med_density),
    "q25_cell_per_km2": q25,
    "cold_cells_count": len(cold_cells),
    "cold_cells_top10": [{"cell": c["cell"], "neighbourhood": c["neighbourhood"],
                          "service_pois": c["service_pois"], "per_km2": c["per_km2"]}
                         for c in cold_cells[:10]],
    "top_gap_neighbourhoods": records[:5],
    "service_groups": dict(group_totals.most_common()),
}
json.dump(stats, open("out/gap_stats.json", "w"), ensure_ascii=False, indent=1)

print("median service/km2:", round(med_density))
print("q25 cell per_km2:", q25, "cold cells:", len(cold_cells))
print("\nTop gap neighbourhoods:")
for r in records[:8]:
    print(f"  {r['neighbourhood']}: score={r['gap_score']} svc/km2={r['service_per_km2']} "
          f"zero_types={r['zero_types']} any400={r['any_pct_400']}%")
print("\nColdest cells (per_km2):")
for c in cold_cells[:5]:
    print(f"  {c['cell']} {c['neighbourhood']}: {c['service_pois']} svc, {c['per_km2']}/km2")
