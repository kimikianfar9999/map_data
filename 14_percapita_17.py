"""Per-capita service density for region 17.

Population by neighbourhood from Tehran municipality data (data.tehran.ir, ~1395),
published via d-learn.ir. Services are all POI groups except building/traffic/other.
Output: out/region17_population.csv, out/region17_percapita.csv, out/percapita_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
access = json.load(open("out/access.json"))

SKIP_GROUPS = {"ساختمان و عارضه", "معابر و علائم ترافیکی", "سایر"}

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

# population by neighbourhood (data.tehran.ir, ~1395)
POP = {
    "یافت آباد شمالی": 25792,
    "سجاد": 25174,
    "ابوذر شرقی": 22920,
    "باغ خزانه": 22736,
    "گلچین": 21417,
    "بلورسازی": 21145,
    "آذری": 20420,
    "جلیلی": 20061,
    "وصفنارد": 19735,
    "زهتابی": 19359,
    "ابوذر غربی": 18554,
    "مقدم": 15628,
    "امام زاده حسن": 14553,
    "زمزم": 10860,
}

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

# service counts by neighbourhood (all service groups)
svc_total = Counter()
svc_by_group = defaultdict(Counter)
for r in rows:
    if r["group"] in SKIP_GROUPS:
        continue
    nb = r["neighbourhood"] or "(نامشخص)"
    svc_total[nb] += 1
    svc_by_group[nb][r["group"]] += 1

access_by = {r["area"]: r for r in access["rows"]}

# write population file
pop_rows = [{"neighbourhood": k, "population": v,
             "source": "data.tehran.ir", "year": "~1395"} for k, v in POP.items()]
with open("out/region17_population.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=["neighbourhood", "population", "source", "year"])
    w.writeheader()
    for r in pop_rows:
        w.writerow(r)

records = []
for nb, pop in POP.items():
    ak = area_km2.get(nb, 0)
    total = svc_total.get(nb, 0)
    a = access_by.get(nb, {})
    def n(key):
        try:
            return int(a.get(key, 0) or 0)
        except (TypeError, ValueError):
            return 0
    rec = {
        "neighbourhood": nb,
        "population": pop,
        "area_km2": round(ak, 2),
        "population_per_km2": round(pop / ak) if ak else 0,
        "service_pois": total,
        "service_per_1000": round(total / pop * 1000, 1) if pop else 0,
        "school_count": n("school_count"),
        "school_per_1000": round(n("school_count") / pop * 1000, 2) if pop else 0,
        "pharmacy_count": n("pharmacy_count"),
        "pharmacy_per_1000": round(n("pharmacy_count") / pop * 1000, 2) if pop else 0,
        "park_count": n("park_count"),
        "park_per_1000": round(n("park_count") / pop * 1000, 2) if pop else 0,
        "bakery_count": n("bakery_count"),
        "bakery_per_1000": round(n("bakery_count") / pop * 1000, 2) if pop else 0,
    }
    records.append(rec)

records.sort(key=lambda r: r["service_per_1000"])

cols = list(records[0].keys())
with open("out/region17_percapita.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in records:
        w.writerow(r)

total_pop = sum(POP.values())
total_svc = sum(svc_total.get(nb, 0) for nb in POP)
svc_per_1000_all = round(total_svc / total_pop * 1000, 1)

# group-level per capita
group_totals = Counter()
for r in rows:
    if r["group"] not in SKIP_GROUPS:
        group_totals[r["group"]] += 1
group_percapita = {g: round(n / total_pop * 1000, 2) for g, n in group_totals.items()}

stats = {
    "source": "data.tehran.ir (Tehran municipality), ~1395, via d-learn.ir",
    "neighbourhoods": len(records),
    "total_population": total_pop,
    "total_services": total_svc,
    "district_service_per_1000": svc_per_1000_all,
    "median_service_per_1000": records[len(records) // 2]["service_per_1000"],
    "lowest_service_per_1000": records[:5],
    "highest_service_per_1000": list(reversed(records[-5:])),
    "group_per_1000": dict(sorted(group_percapita.items(), key=lambda kv: -kv[1])),
}
json.dump(stats, open("out/percapita_stats.json", "w"), ensure_ascii=False, indent=1)

print("population total:", total_pop, "services:", total_svc, "per 1000:", svc_per_1000_all)
print("\nWeakest (services per 1000 people):")
for r in records[:6]:
    print(f"  {r['neighbourhood']}: pop={r['population']} svc={r['service_pois']} -> {r['service_per_1000']}/1000")
print("\nStrongest:")
for r in records[-4:]:
    print(f"  {r['neighbourhood']}: {r['service_per_1000']}/1000")
