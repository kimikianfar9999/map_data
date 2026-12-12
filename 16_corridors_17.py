"""Commercial corridors in region 17.

Find 100 m chunks of main roads (primary/secondary/tertiary/trunk) with a cluster
of service POIs within 50 m, merge adjacent chunks into corridors, and rank them.
Output: out/region17_corridors.geojson, out/region17_corridors.csv, out/corridor_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.geometry import LineString, MultiLineString, Point, shape, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
roads = [json.loads(l) for l in open("data/raw_roads.jsonl")]

SKIP_GROUPS = {"ساختمان و عارضه", "معابر و علائم ترافیکی", "سایر"}
MAIN = {"primary", "secondary", "tertiary", "trunk",
        "primary_link", "secondary_link", "tertiary_link", "trunk_link"}

LAT0 = poly.centroid.y
LON0 = poly.centroid.x
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

def to_m(lon, lat):
    return ((lon - LON0) * MX, (lat - LAT0) * MY)

# service points in metres
svc_pts = []
for r in rows:
    if r["group"] in SKIP_GROUPS:
        continue
    try:
        lon, lat = float(r["lon"]), float(r["lat"])
    except (TypeError, ValueError):
        continue
    svc_pts.append({"x": (lon - LON0) * MX, "y": (lat - LAT0) * MY,
                    "lon": lon, "lat": lat, "name": r["name"], "group": r["group"]})
tree = STRtree([Point(p["x"], p["y"]) for p in svc_pts])

def split_line(line, step_m=100.0):
    """Split a lon/lat LineString into pieces of about step_m metres."""
    out = []
    cur = [line.coords[0]]
    acc = 0.0
    for (x1, y1), (x2, y2) in zip(line.coords, line.coords[1:]):
        seg = math.hypot((x2 - x1) * MX, (y2 - y1) * MY)
        if seg == 0:
            continue
        t = 0.0
        while acc + seg - t > step_m:
            need = step_m - acc
            frac = need / seg
            nx = x1 + (x2 - x1) * (t + frac)
            ny = y1 + (y2 - y1) * (t + frac)
            cur.append((nx, ny))
            out.append(LineString(cur))
            cur = [(nx, ny)]
            t += frac
            acc = 0.0
            seg = math.hypot((x2 - nx) * MX, (y2 - ny) * MY)
            x1, y1 = nx, ny
        cur.append((x2, y2))
        acc += seg
    if len(cur) >= 2:
        out.append(LineString(cur))
    return out

# neighbourhood polygons
nb_polys = []
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    nb_polys.append((p["name"], g if g.is_valid else g.buffer(0)))

def nb_of(lon, lat):
    pt = Point(lon, lat)
    for name, g in nb_polys:
        if g.contains(pt):
            return name
    return ""

chunks = []
for r in roads:
    if r.get("highway") not in MAIN:
        continue
    coords = r.get("__coords") or []
    if len(coords) < 2:
        continue
    g = LineString(coords)
    if not g.intersects(poly):
        continue
    g = g.intersection(poly)
    if g.is_empty:
        continue
    lines = []
    if g.geom_type == "LineString":
        lines = [g]
    elif g.geom_type == "MultiLineString":
        lines = list(g.geoms)
    else:
        continue
    for ln in lines:
        if ln.length <= 0:
            continue
        for idx, ch in enumerate(split_line(ln, 100.0)):
            ch_m = LineString([to_m(x, y) for x, y in ch.coords])
            hits = tree.query(ch_m.buffer(50))
            idxs = [int(i) for i in hits if ch_m.distance(Point(svc_pts[int(i)]["x"], svc_pts[int(i)]["y"])) <= 50]
            if len(idxs) < 4:
                continue
            mid = ch.interpolate(0.5, normalized=True)
            chunks.append({
                "road": r.get("name") or "(بی‌نام)",
                "osm_id": r.get("__osm", ""),
                "highway": r.get("highway"),
                "idx": idx,
                "line": ch,
                "length_m": round(ch_m.length, 1),
                "services": len(idxs),
                "poi_idxs": set(idxs),
                "mid": (mid.x, mid.y),
                "neighbourhood": nb_of(mid.x, mid.y),
            })

# union chunks with the same road name within 200 m
parent = list(range(len(chunks)))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[rb] = ra

for i in range(len(chunks)):
    for j in range(i + 1, len(chunks)):
        if chunks[i]["road"] != chunks[j]["road"]:
            continue
        # unnamed roads: do not merge separate ways that happen to be close
        if chunks[i]["road"] == "(بی‌نام)" and chunks[i]["osm_id"] != chunks[j]["osm_id"]:
            continue
        dx = (chunks[i]["mid"][0] - chunks[j]["mid"][0]) * MX
        dy = (chunks[i]["mid"][1] - chunks[j]["mid"][1]) * MY
        if math.hypot(dx, dy) <= 200:
            union(i, j)

clusters = defaultdict(list)
for i in range(len(chunks)):
    clusters[find(i)].append(chunks[i])

corridors = []
for members in clusters.values():
    poi_set = set()
    for c in members:
        poi_set |= c["poi_idxs"]
    geom = unary_union([c["line"] for c in members])
    length_m = sum(c["length_m"] for c in members)
    services = len(poi_set)
    corridors.append({
        "name": members[0]["road"],
        "highway": members[0]["highway"],
        "neighbourhood": Counter(c["neighbourhood"] for c in members).most_common(1)[0][0],
        "chunks": len(members),
        "length_m": round(length_m, 1),
        "services": services,
        "services_per_100m": round(services / max(1, length_m) * 100, 2),
        "geometry": geom,
    })

corridors.sort(key=lambda c: (-c["services"], -c["services_per_100m"]))

# GeoJSON
features = []
for i, c in enumerate(corridors, 1):
    features.append({
        "type": "Feature",
        "geometry": mapping(c["geometry"]),
        "properties": {
            "corridor_id": i,
            "name": c["name"],
            "highway": c["highway"],
            "neighbourhood": c["neighbourhood"],
            "chunks": c["chunks"],
            "length_m": c["length_m"],
            "services": c["services"],
            "services_per_100m": c["services_per_100m"],
        },
    })
json.dump({"type": "FeatureCollection", "features": features},
          open("out/region17_corridors.geojson", "w"), ensure_ascii=False)

with open("out/region17_corridors.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh)
    w.writerow(["rank", "name", "highway", "neighbourhood", "chunks", "length_m",
                "services", "services_per_100m"])
    for i, c in enumerate(corridors, 1):
        w.writerow([i, c["name"], c["highway"], c["neighbourhood"], c["chunks"],
                    c["length_m"], c["services"], c["services_per_100m"]])

stats = {
    "main_road_chunks_with_cluster": len(chunks),
    "corridors": len(corridors),
    "top": [{k: c[k] for k in ("name", "neighbourhood", "length_m", "services", "services_per_100m")}
            for c in corridors[:10]],
}
json.dump(stats, open("out/corridor_stats.json", "w"), ensure_ascii=False, indent=1)

print("qualifying chunks:", len(chunks), "corridors:", len(corridors))
for c in corridors[:10]:
    print(f"  {c['name']} ({c['neighbourhood']}): {c['services']} svc over {c['length_m']} m, "
          f"{c['services_per_100m']}/100m")
