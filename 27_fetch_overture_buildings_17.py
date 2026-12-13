"""Fetch independent building footprints for region 17 from Overture Maps.

OSM maps only a small part of the buildings in region 17 (254 footprints).
This script takes footprints from Overture Maps (release 2026-11-18.0), which
mixes several sources, so we can measure how much OSM misses.

Output: data/overture_buildings_17.jsonl
  one record per building: __osm (Overture id), __coords (lon/lat ring),
  __area_m2, height, num_floors, class, sources
Run: python3 27_fetch_overture_buildings_17.py
"""
import json
import math

import duckdb
import shapely.wkb
from shapely import wkt
from shapely.affinity import scale

RELEASE = "2026-11-18.0"
OUT = "data/overture_buildings_17.jsonl"

poly = wkt.loads(open("data/boundary_17.wkt").read())
LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

minx, miny, maxx, maxy = poly.bounds

con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")

query = f"""
SELECT id, geometry, height, num_floors, class, sources
FROM read_parquet('s3://overturemaps-us-west-2/release/{RELEASE}/theme=buildings/type=building/*.parquet')
WHERE bbox.xmin > {minx} AND bbox.xmax < {maxx}
  AND bbox.ymin > {miny} AND bbox.ymax < {maxy}
"""
rows = con.execute(query).fetchall()
print("overture rows in bbox:", len(rows))

written = 0
inside = 0
with open(OUT, "w", encoding="utf-8") as fh:
    for oid, geom_wkb, height, floors, cls, sources in rows:
        try:
            g = shapely.wkb.loads(bytes(geom_wkb))
        except Exception:
            continue
        if g.is_empty:
            continue
        if g.geom_type == "MultiPolygon":
            g = max(g.geoms, key=lambda p: p.area)
        if g.geom_type != "Polygon":
            continue
        c = g.centroid
        if not poly.contains(c):
            continue
        inside += 1
        gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
        coords = [[round(x, 7), round(y, 7)] for x, y in g.exterior.coords]
        rec = {
            "__osm": oid,
            "__coords": coords,
            "__area_m2": round(gm.area, 1),
            "height": float(height) if height is not None else None,
            "num_floors": int(floors) if floors is not None else None,
            "class": cls,
            "sources": [s.get("dataset") if isinstance(s, dict) else s for s in (sources or [])],
        }
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        written += 1

print("inside district:", inside, "written:", written)
with_height = 0
total = 0
for line in open(OUT, encoding="utf-8"):
    r = json.loads(line)
    total += 1
    if r["height"] or r["num_floors"]:
        with_height += 1
print(f"height or floors known: {with_height}/{total}")
print("OUT:", OUT)
