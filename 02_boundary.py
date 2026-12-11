"""Extract the District 17 boundary polygon (relation 6729502) from the Iran extract.

Pass 1 caches node coordinates for a padded Tehran bbox so that way geometry can be
built without osmium's location index.
"""
import json
import pickle

import osmium
from shapely.geometry import LineString, mapping
from shapely.ops import polygonize, unary_union

PBF = "data/iran.osm.pbf"
RID = 6729502

members = {"outer": [], "inner": []}
tags = {}


class RH(osmium.SimpleHandler):
    def relation(self, r):
        if r.id != RID:
            return
        tags.update({k: v for k, v in r.tags})
        for m in r.members:
            if m.type == "w":
                members["inner" if m.role == "inner" else "outer"].append(m.ref) if m.role in ("inner", "outer", "") else None


RH().apply_file(PBF, locations=False)
print("tags:", tags.get("name"), "| outer ways:", len(members["outer"]),
      "| inner ways:", len(members["inner"]))

need = set(members["outer"]) | set(members["inner"])
ways = {}


class WH(osmium.SimpleHandler):
    def way(self, w):
        if w.id in need:
            ways[w.id] = [n.ref for n in w.nodes]


WH().apply_file(PBF, locations=False)

node_ids = {n for ids in ways.values() for n in ids}
coords = {}


class NH(osmium.SimpleHandler):
    def node(self, n):
        if n.id in node_ids:
            coords[n.id] = (round(n.location.lon, 7), round(n.location.lat, 7))


NH().apply_file(PBF, locations=False)
print("ways:", len(ways), "| nodes resolved:", len(coords), "/", len(node_ids))


def rings(ids):
    lines = []
    for w in ids:
        pts = [coords[n] for n in ways.get(w, []) if n in coords]
        if len(pts) >= 2:
            lines.append(LineString(pts))
    if not lines:
        return []
    polys = list(polygonize(unary_union(lines)))
    if not polys:
        pts = [p for w in ids for p in [coords[n] for n in ways.get(w, []) if n in coords]]
        polys = [LineString(pts).convex_hull]
    return polys


poly = unary_union(rings(members["outer"])).buffer(0)
if members["inner"]:
    inner = rings(members["inner"])
    if inner:
        poly = poly.difference(unary_union(inner)).buffer(0)
print("type:", poly.geom_type, "| area km2:",
      round(poly.area * 111.32 * 111.32 * 0.81, 2),
      "| centroid:", [round(c, 5) for c in (poly.centroid.x, poly.centroid.y)])

open("data/boundary_17.wkt", "w").write(poly.wkt)
json.dump({"type": "Feature",
           "properties": {"name": tags.get("name"), "osm_id": "relation/%d" % RID},
           "geometry": mapping(poly)},
          open("data/boundary_17.geojson", "w"), ensure_ascii=False)
minx, miny, maxx, maxy = poly.bounds
json.dump({"minlon": minx, "minlat": miny, "maxlon": maxx, "maxlat": maxy},
          open("data/bbox.json", "w"))
print("bbox:", [round(v, 5) for v in poly.bounds])
