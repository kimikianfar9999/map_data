"""Population-weighted service accessibility on Overture footprints.

Uses the Overture-based building population from
31_building_population_overture_17.py. For each building centroid, the distance
to the nearest existing service (school, pharmacy, park, bakery) is computed.
Population within 400 m of at least one service of each type, and of any of the
four types, is then reported by neighbourhood.

Outputs:
  out/region17_access_overture.csv
  out/access_overture_stats.json
"""
import csv
import json
import math
from collections import defaultdict

from shapely import wkt
from shapely.geometry import shape, Point

DISTRICT = wkt.loads(open("data/boundary_17.wkt").read())
LAT0 = DISTRICT.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
RADIUS = 400.0

areas_fc = json.load(open("data/areas_17.geojson"))
pois = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
bpop = json.load(open("out/region17_building_population_overture.geojson"))

nb_polys = {}
nb_area = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    nb_polys[p["name"]] = g
    nb_area[p["name"]] = g.area * MX * MY / 1e6

# service points
service_types = [("school", "مدرسه"), ("pharmacy", "داروخانه"),
                 ("park", "پارک"), ("bakery", "نانوایی")]
svc_pts = {}
for raw, label in service_types:
    svc_pts[raw] = [(float(r["lon"]), float(r["lat"])) for r in pois
                    if r.get("category_raw") == raw and r.get("lon") and r.get("lat")]

def dist_m(a, b):
    return math.hypot((a[0] - b[0]) * MX, (a[1] - b[1]) * MY)

buildings = []
for f in bpop["features"]:
    p = f["properties"]
    g = shape(f["geometry"])
    c = g.centroid
    nb = p.get("neighbourhood") or ""
    if not nb:
        for name, poly in nb_polys.items():
            if poly.contains(c):
                nb = name
                break
    pop = float(p.get("population_estimate") or 0)
    dists = {}
    within = {}
    for raw, label in service_types:
        if svc_pts[raw]:
            d = min(dist_m((c.x, c.y), pt) for pt in svc_pts[raw])
        else:
            d = float("inf")
        dists[raw] = d
        within[raw] = d <= RADIUS
    any_within = any(within[raw] for raw, _ in service_types)
    buildings.append({
        "neighbourhood": nb,
        "population": pop,
        "distances": dists,
        "within": within,
        "any_within": any_within,
    })

# aggregate
agg = {nb: {"population": 0.0,
            "school": 0.0, "pharmacy": 0.0, "park": 0.0, "bakery": 0.0,
            "any": 0.0, "count": 0} for nb in nb_polys}
for b in buildings:
    nb = b["neighbourhood"]
    if nb not in agg:
        continue
    a = agg[nb]
    a["population"] += b["population"]
    a["count"] += 1
    for raw, _ in service_types:
        if b["within"][raw]:
            a[raw] += b["population"]
    if b["any_within"]:
        a["any"] += b["population"]

rows = []
for nb in sorted(nb_polys, key=lambda n: -agg[n]["population"]):
    a = agg[nb]
    pop = a["population"]
    row = {
        "neighbourhood": nb,
        "buildings": a["count"],
        "population_estimate": round(pop),
        "population_within_400m_school": round(a["school"]),
        "population_within_400m_pharmacy": round(a["pharmacy"]),
        "population_within_400m_park": round(a["park"]),
        "population_within_400m_bakery": round(a["bakery"]),
        "population_within_400m_any_key_service": round(a["any"]),
        "share_school_pct": round(a["school"] / pop * 100, 1) if pop else 0,
        "share_pharmacy_pct": round(a["pharmacy"] / pop * 100, 1) if pop else 0,
        "share_park_pct": round(a["park"] / pop * 100, 1) if pop else 0,
        "share_bakery_pct": round(a["bakery"] / pop * 100, 1) if pop else 0,
        "share_any_key_service_pct": round(a["any"] / pop * 100, 1) if pop else 0,
    }
    rows.append(row)

cols = list(rows[0].keys())
with open("out/region17_access_overture.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in rows:
        w.writerow(r)

# district totals
tot_pop = sum(r["population_estimate"] for r in rows)
def dsum(key):
    return sum(r[key] for r in rows)
stats = {
    "method": ("برای هر قطعهٔ Overture، فاصلهٔ خط مستقیم تا نزدیک‌ترین خدمت موجود "
               "(مدرسه، داروخانه، پارک، نانوایی) محاسبه شد. جمعیت قطعه اگر این فاصله "
               "تا ۴۰۰ متر بود، «پوشش‌یافته» شمرده شد."),
    "radius_m": RADIUS,
    "buildings": len(buildings),
    "population_estimate": round(tot_pop),
    "population_within_400m": {
        "school": round(dsum("population_within_400m_school")),
        "pharmacy": round(dsum("population_within_400m_pharmacy")),
        "park": round(dsum("population_within_400m_park")),
        "bakery": round(dsum("population_within_400m_bakery")),
        "any_key_service": round(dsum("population_within_400m_any_key_service")),
    },
    "share_pct": {
        "school": round(dsum("population_within_400m_school") / tot_pop * 100, 1) if tot_pop else 0,
        "pharmacy": round(dsum("population_within_400m_pharmacy") / tot_pop * 100, 1) if tot_pop else 0,
        "park": round(dsum("population_within_400m_park") / tot_pop * 100, 1) if tot_pop else 0,
        "bakery": round(dsum("population_within_400m_bakery") / tot_pop * 100, 1) if tot_pop else 0,
        "any_key_service": round(dsum("population_within_400m_any_key_service") / tot_pop * 100, 1) if tot_pop else 0,
    },
    "worst_neighbourhoods_by_any_access": sorted(rows, key=lambda r: r["share_any_key_service_pct"])[:5],
    "limits": "فاصله خط مستقیم است، نه مسیر پیاده.",
}
json.dump(stats, open("out/access_overture_stats.json", "w"), ensure_ascii=False, indent=1)

print("buildings:", len(buildings), "population:", round(tot_pop))
print("within 400 m (% of population):",
      {k: stats["share_pct"][k] for k in stats["share_pct"]})
print("worst by any-key-service access:")
for r in stats["worst_neighbourhoods_by_any_access"]:
    print(f"  {r['neighbourhood']}: {r['share_any_key_service_pct']}%")
