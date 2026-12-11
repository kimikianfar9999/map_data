"""Service heat grid: 200 m cells with amenity/service counts across the district."""
import csv
import json
import math
from collections import Counter

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import box, mapping, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
poly_m = scale(poly, xfact=MX, yfact=MY, origin=(0, 0))
minx, miny, maxx, maxy = poly_m.bounds
CELL = 200.0

# objs = building footprints, street furniture and unnamed leftovers: not services
SKIP_GROUPS = {"ساختمان و عارضه", "معابر و علائم ترافیکی", "سایر"}

areas = [(f["properties"]["name"], shape(f["geometry"]))
         for f in json.load(open("data/areas_17.geojson"))["features"]]


def nb_of(pt):
    for name, g in areas:
        if g.contains(pt):
            return name
    return ""


rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))

buckets = {}
for r in rows:
    try:
        lon, lat = float(r["lon"]), float(r["lat"])
    except (ValueError, KeyError):
        continue
    key = (int((lon * MX - minx) // CELL), int((lat * MY - miny) // CELL))
    b = buckets.setdefault(key, {"service": 0, "total": 0, "groups": Counter()})
    b["total"] += 1
    if r["group"] not in SKIP_GROUPS:
        b["service"] += 1
        b["groups"][r["group"]] += 1

feats = []
for key, b in buckets.items():
    if key[0] < 0 or key[1] < 0:
        continue
    x0 = minx + key[0] * CELL
    y0 = miny + key[1] * CELL
    g = box(x0, y0, x0 + CELL, y0 + CELL).intersection(poly_m)
    if g.is_empty or g.area < 1:
        continue
    gll = scale(g, xfact=1 / MX, yfact=1 / MY, origin=(0, 0))
    area_km2 = g.area / 1e6
    svc = b["service"]
    top = b["groups"].most_common(1)
    feats.append({
        "type": "Feature",
        "geometry": mapping(gll),
        "properties": {
            "cell": "%d_%d" % key,
            "neighbourhood": nb_of(gll.representative_point()),
            "service_pois": svc,
            "all_pois": b["total"],
            "area_km2": round(area_km2, 4),
            "per_km2": round(svc / area_km2) if area_km2 else 0,
            "top_group": top[0][0] if top else "",
        },
    })

feats.sort(key=lambda f: -f["properties"]["per_km2"])
svc_vals = sorted(f["properties"]["service_pois"] for f in feats if f["properties"]["service_pois"] > 0)
vals = sorted(f["properties"]["per_km2"] for f in feats if f["properties"]["service_pois"] > 0)

# colour classes from the real distribution, not a guess
bins = []
for q in (0.5, 0.7, 0.82, 0.9, 0.95, 0.98):
    v = vals[min(len(vals) - 1, int(q * len(vals)))]
    if not bins or v > bins[-1]:
        bins.append(v)
if vals and vals[-1] > bins[-1]:
    bins.append(vals[-1])
bins = sorted(set(v for v in bins if v > 0))
RAMP = ["#fee391", "#fec44f", "#fe9929", "#ec7014", "#cc4c02", "#993404", "#662506"]
colors = RAMP[:len(bins)]

prev, legend = 0, []
for b in bins:
    legend.append("%d–%d" % (prev + 1, b) if b > prev + 1 else str(b))
    prev = b

by_nb = Counter()
for r in rows:
    if r["group"] in SKIP_GROUPS:
        continue
    by_nb[r["neighbourhood"] or "(نامشخص)"] += 1

svc_total = sum(svc_vals)
# empty cells are not drawn: they would take the colour of the lowest class
feats_all = feats
feats = [f for f in feats if f["properties"]["service_pois"] > 0]
stats = {
    "cell_size_m": CELL,
    "cells": len(feats_all),
    "cells_with_service": len(vals),
    "cells_without_service": len(feats_all) - len(vals),
    "service_pois": svc_total,
    "max_per_km2": vals[-1] if vals else 0,
    "median_per_km2": vals[len(vals) // 2] if vals else 0,
    "bins": bins,
    "colors": colors,
    "legend": legend,
    "excluded_groups": sorted(SKIP_GROUPS),
    "service_groups": dict(Counter(
        r["group"] for r in rows if r["group"] not in SKIP_GROUPS).most_common()),
    "by_neighbourhood": [{"name": k, "service_pois": v} for k, v in by_nb.most_common()],
    "top_cells": [{"neighbourhood": f["properties"]["neighbourhood"],
                   "service_pois": f["properties"]["service_pois"],
                   "per_km2": f["properties"]["per_km2"]}
                  for f in feats[:5]],
}
json.dump({"type": "FeatureCollection", "features": feats},
          open("out/region17_heat.geojson", "w"), ensure_ascii=False)
json.dump(stats, open("out/heat_stats.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False, indent=1))
