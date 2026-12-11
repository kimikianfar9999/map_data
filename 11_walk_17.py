"""Walk network and map layers: pedestrian lines, address points, building neighbourhoods."""
import csv
import json
import math

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import LineString, Point, mapping, shape
from shapely.strtree import STRtree

poly = wkt.loads(open("data/boundary_17.wkt").read())
LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

WALK = {"footway", "steps", "path", "pedestrian", "corridor"}


def len_m(g):
    total = 0.0
    for p in getattr(g, "geoms", [g]):
        xy = list(p.coords)
        for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
            total += math.hypot((x2 - x1) * MX, (y2 - y1) * MY)
    return total


def to_m(g):
    return scale(g, xfact=MX, yfact=MY, origin=(0, 0))


areas = json.load(open("data/areas_17.geojson"))["features"]
areas = [(f["properties"]["name"], shape(f["geometry"])) for f in areas]


def nb_of(pt):
    for name, g in areas:
        if g.contains(pt):
            return name
    return ""


# ---------------------------------------------------------------- walk lines
walk_feats = []
by_type = {}
for line in open("data/raw_roads.jsonl"):
    t = json.loads(line)
    hw = t.get("highway")
    if hw not in WALK:
        continue
    pts = t.get("__coords") or []
    if len(pts) < 2:
        continue
    try:
        g = LineString(pts)
    except Exception:
        continue
    if g.is_empty or not poly.intersects(g):
        continue
    gi = g.intersection(poly)
    if gi.is_empty:
        continue
    parts = [p for p in getattr(gi, "geoms", [gi]) if p.geom_type == "LineString"]
    if not parts:
        continue
    length = sum(len_m(p) for p in parts)
    if length < 3:
        continue
    mid = gi.interpolate(0.5, normalized=True)
    name = t.get("name") or t.get("name:fa") or ""
    by_type[hw] = round(by_type.get(hw, 0) + length / 1000, 3)
    walk_feats.append({
        "type": "Feature",
        "geometry": mapping(gi),
        "properties": {
            "osm_id": t["__osm"],
            "name": name,
            "highway": hw,
            "surface": t.get("surface", ""),
            "length_m": round(length),
            "neighbourhood": nb_of(mid),
        },
    })

walk_km = round(sum(f["properties"]["length_m"] for f in walk_feats) / 1000, 1)
print("walk segments:", len(walk_feats), "km:", walk_km)
json.dump({"type": "FeatureCollection", "features": walk_feats},
          open("out/region17_walk.geojson", "w"), ensure_ascii=False)

walk_area = {}
for f in walk_feats:
    n = f["properties"]["neighbourhood"] or "(نامشخص)"
    walk_area[n] = walk_area.get(n, 0) + f["properties"]["length_m"]
walk_area_km = {k: round(v / 1000, 2) for k, v in walk_area.items()}

# ---------------------------------------------------------------- buildings
bld_fc = json.load(open("out/region17_buildings.geojson"))
bld_geoms = []
for f in bld_fc["features"]:
    g = shape(f["geometry"])
    f["properties"]["neighbourhood"] = nb_of(g.representative_point())
    bld_geoms.append(to_m(g))
json.dump(bld_fc, open("out/region17_buildings.geojson", "w"), ensure_ascii=False)
print("buildings tagged:", len(bld_fc["features"]))

# ---------------------------------------------------------------- address points
tree = STRtree(bld_geoms)
addr_fc = []
with_gap = 0
addr_rows = list(csv.DictReader(open("out/region17_addresses.csv", encoding="utf-8-sig")))
for r in addr_rows:
    lon, lat = float(r["lon"]), float(r["lat"])
    pt = to_m(Point(lon, lat))
    d = bld_geoms[tree.nearest(pt)].distance(pt)
    has = d <= 30
    if not has:
        with_gap += 1
    addr_fc.append({
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {
            "osm_id": r["osm_id"],
            "street": r["street"],
            "housenumber": r["housenumber"],
            "neighbourhood": nb_of(Point(lon, lat)),
            "nearest_building_m": round(d),
            "has_building": has,
        },
    })
json.dump({"type": "FeatureCollection", "features": addr_fc},
          open("out/region17_addresses.geojson", "w"), ensure_ascii=False)

stats = {
    "walk_km": walk_km,
    "walk_segments": len(walk_feats),
    "walk_by_type_km": dict(sorted(by_type.items(), key=lambda kv: -kv[1])),
    "walk_areas_km": dict(sorted(walk_area_km.items(), key=lambda kv: -kv[1])),
    "buildings": len(bld_fc["features"]),
    "buildings_without_neighbourhood": sum(
        1 for f in bld_fc["features"] if not f["properties"]["neighbourhood"]),
    "addresses": len(addr_fc),
    "addresses_with_building": len(addr_fc) - with_gap,
    "addresses_without_building": with_gap,
    "addresses_without_building_pct": round(with_gap / len(addr_fc) * 100, 1) if addr_fc else 0,
}
json.dump(stats, open("out/walk_stats.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False, indent=1))
