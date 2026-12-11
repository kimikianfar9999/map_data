"""Building footprints and address points inside District 17."""
import csv
import json
import math

from shapely import wkt
from shapely.geometry import Point, Polygon, mapping

poly = wkt.loads(open("data/boundary_17.wkt").read())
LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574


def area_m2(g):
    return g.area * MX * MY


rows = []
for line in open("data/raw_buildings.jsonl"):
    t = json.loads(line)
    pts = t.get("__coords") or []
    if len(pts) < 3:
        continue
    if pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    try:
        g = Polygon(pts)
    except Exception:
        continue
    if not g.is_valid:
        g = g.buffer(0)
    if g.is_empty:
        continue
    if not poly.intersects(g):
        continue
    gi = g.intersection(poly)
    if gi.is_empty:
        continue
    c = gi.representative_point()
    a = area_m2(gi)
    if a < 4:
        continue
    name = t.get("name") or t.get("name:fa") or ""
    rows.append({
        "osm_id": t["__osm"],
        "name": name,
        "building": t.get("building", ""),
        "levels": t.get("building:levels", ""),
        "addr:street": t.get("addr:street", ""),
        "addr:housenumber": t.get("addr:housenumber", ""),
        "addr:postcode": t.get("addr:postcode", ""),
        "area_m2": round(a),
        "lat": round(c.y, 7),
        "lon": round(c.x, 7),
        "_geom": gi,
    })

rows.sort(key=lambda r: -r["area_m2"])
print("buildings inside district:", len(rows))

cols = ["osm_id", "name", "building", "levels", "addr:street", "addr:housenumber",
        "addr:postcode", "area_m2", "lat", "lon"]
with open("out/region17_buildings.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)

feats = [{"type": "Feature",
          "geometry": mapping(r["_geom"]),
          "properties": {k: r[k] for k in cols}}
         for r in rows]
json.dump({"type": "FeatureCollection", "features": feats},
          open("out/region17_buildings.geojson", "w"), ensure_ascii=False)

# ---------------------------------------------------------------- address points
addr = []
for line in open("data/raw_addresses.jsonl"):
    t = json.loads(line)
    lon, lat = t.get("__lon"), t.get("__lat")
    if lon is None or not poly.contains(Point(lon, lat)):
        continue
    addr.append({"osm_id": t["__osm"],
                 "housenumber": t.get("addr:housenumber", ""),
                 "street": t.get("addr:street", ""),
                 "postcode": t.get("addr:postcode", ""),
                 "city": t.get("addr:city", ""),
                 "lat": round(lat, 7), "lon": round(lon, 7)})

acols = ["osm_id", "housenumber", "street", "postcode", "city", "lat", "lon"]
with open("out/region17_addresses.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=acols)
    w.writeheader()
    for r in addr:
        w.writerow(r)
print("address points inside district:", len(addr))

bld_with_addr = sum(1 for r in rows if r["addr:street"] and r["addr:housenumber"])
stats = {
    "buildings": len(rows),
    "buildings_named": sum(1 for r in rows if r["name"]),
    "buildings_with_addr": bld_with_addr,
    "buildings_with_levels": sum(1 for r in rows if r["levels"]),
    "buildings_area_km2": round(sum(r["area_m2"] for r in rows) / 1e6, 2),
    "buildings_area_median_m2": sorted(r["area_m2"] for r in rows)[len(rows) // 2] if rows else 0,
    "addresses": len(addr),
    "addresses_with_street": sum(1 for r in addr if r["street"]),
    "district_km2": 8.18,
}
json.dump(stats, open("out/buildings_stats.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False, indent=1))
