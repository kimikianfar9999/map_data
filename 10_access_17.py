"""Straight-line access to key services per neighbourhood / zone.

Method: project local coordinates to metres (equirectangular), buffer each facility
point, intersect the buffer with the area polygon, and report the share of the area
that is within 400 m (about 5 minutes on foot) and 800 m (about 10 minutes).
"""
import csv
import json
import math

from shapely import union_all, wkt
from shapely.geometry import Point, shape
from shapely.ops import transform

poly = wkt.loads(open("data/boundary_17.wkt").read())
LAT0 = poly.centroid.y
LON0 = poly.centroid.x
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574


def to_m(x, y, z=None):
    return ((x - LON0) * MX, (y - LAT0) * MY)


def from_m(x, y, z=None):
    return (x / MX + LON0, y / MY + LAT0)


rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
areas_fc = json.load(open("data/areas_17.geojson"))

FACILITIES = [
    ("school", "مدرسه", "school"),
    ("pharmacy", "داروخانه", "pharmacy"),
    ("park", "پارک", "park"),
    ("bakery", "نانوایی", "bakery"),
]
RADII = [400, 800]

out = []
for f in areas_fc["features"]:
    p = f["properties"]
    g = shape(f["geometry"])
    if not g.is_valid:
        g = g.buffer(0)
    gm = transform(to_m, g)
    name = p.get("name", "")
    level = str(p.get("level", ""))
    row = {"area": name, "level": level, "osm_id": p.get("osm_id", "")}
    for key, label, raw in FACILITIES:
        pts = [Point(float(r["lon"]), float(r["lat"])) for r in rows
               if r["category_raw"] == raw]
        row[f"{key}_count"] = sum(1 for pt in pts if g.contains(pt))
        pms = [transform(to_m, pt) for pt in pts]
        for rad in RADII:
            if pms:
                covered = gm.intersection(union_all([pt.buffer(rad) for pt in pms]))
                share = covered.area / gm.area * 100 if gm.area else 0
            else:
                share = 0
            row[f"{key}_pct_{rad}"] = round(share, 1)
    # all four services together
    allpts = []
    for key, label, raw in FACILITIES:
        allpts += [transform(to_m, Point(float(r["lon"]), float(r["lat"])))
                   for r in rows if r["category_raw"] == raw]
    for rad in RADII:
        if allpts:
            covered = gm.intersection(union_all([pt.buffer(rad) for pt in allpts]))
            row[f"any_pct_{rad}"] = round(covered.area / gm.area * 100, 1)
        else:
            row[f"any_pct_{rad}"] = 0
    out.append(row)

cols = ["area", "level"] + [c for c in out[0] if c not in ("area", "level")]
with open("out/region17_access.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in out:
        w.writerow(r)

json.dump({"radius_m": RADII, "rows": out,
           "method": "فاصله خط مستقیم؛ ۴۰۰ متر حدود ۵ دقیقه و ۸۰۰ متر حدود ۱۰ دقیقه پیاده"},
          open("out/access.json", "w"), ensure_ascii=False, indent=1)

for r in out:
    print(f"{r['area']} ({r['level']}) | school {r['school_count']} 400m={r['school_pct_400']}% "
          f"| pharmacy {r['pharmacy_count']} 400m={r['pharmacy_pct_400']}% "
          f"| park {r['park_count']} 400m={r['park_pct_400']}% "
          f"| bakery {r['bakery_count']} 400m={r['bakery_pct_400']}% "
          f"| any400 {r['any_pct_400']}% any800 {r['any_pct_800']}%")
