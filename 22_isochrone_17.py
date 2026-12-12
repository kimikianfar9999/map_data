"""Network isochrones for region 17: 5, 10 and 15 minutes on foot.

Walks along every walkable street (data/raw_roads.jsonl, motorways and cycleways
excluded) instead of drawing circles. Walking speed 80 m/min, so the reach radii
are 400, 800 and 1200 m. Multi-source Dijkstra from every school, pharmacy, park
and bakery.
Output: out/region17_isochrones.geojson, out/region17_isochrone_areas.csv,
out/isochrone_stats.json
"""
import csv
import heapq
import json
import math
from collections import defaultdict

from shapely import unary_union, wkt
from shapely.affinity import affine_transform
from shapely.geometry import LineString, mapping, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
roads = [json.loads(l) for l in open("data/raw_roads.jsonl")]
rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))

LAT0 = poly.centroid.y
LON0 = poly.centroid.x
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
SPEED = 80.0
MINUTES = [(5, 400), (10, 800), (15, 1200)]
SERVICES = [("مدرسه", "school"), ("داروخانه", "pharmacy"), ("پارک", "park"), ("نانوایی", "bakery")]


def to_m(lon, lat):
    return ((lon - LON0) * MX, (lat - LAT0) * MY)


def to_deg(x, y):
    return (x / MX + LON0, y / MY + LAT0)


def length_m(a, b):
    return math.hypot((b[0] - a[0]) * MX, (b[1] - a[1]) * MY)


# ---------------------------------------------------------------- graph
WALKABLE = {"footway", "steps", "path", "pedestrian", "living_street", "residential",
            "service", "unclassified", "tertiary", "secondary", "primary", "track",
            "road", "corridor", "tertiary_link", "secondary_link", "primary_link"}

adj = defaultdict(list)
edges = {}
for r in roads:
    hw = r.get("highway")
    if hw not in WALKABLE:
        continue
    coords = r.get("__coords") or []
    if len(coords) < 2:
        continue
    g = LineString(coords)
    if not g.intersects(poly):
        continue
    gi = g.intersection(poly)
    parts = [gi] if gi.geom_type == "LineString" else list(getattr(gi, "geoms", []))
    for ln in parts:
        if ln.geom_type != "LineString":
            continue
        xy = list(ln.coords)
        for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
            a = (round(x1, 6), round(y1, 6))
            b = (round(x2, 6), round(y2, 6))
            if a == b:
                continue
            key = tuple(sorted((a, b)))
            if key in edges:
                continue
            w = length_m(a, b)
            edges[key] = {"a": key[0], "b": key[1], "w": w}
            adj[a].append((b, w))
            adj[b].append((a, w))

nodes = list(adj.keys())
print("walkable street nodes:", len(nodes), "edges:", len(edges))


def nearest_node(lon, lat):
    if not nodes:
        return None
    best, bd = None, 1e18
    for n in nodes:
        d = (n[0] - lon) ** 2 * MX * MX + (n[1] - lat) ** 2 * MY * MY
        if d < bd:
            best, bd = n, d
    return best if bd <= 250 ** 2 else None


def dijkstra(sources, limit):
    dist = {}
    h = []
    for s in sources:
        dist[s] = 0.0
        heapq.heappush(h, (0.0, s))
    while h:
        d, v = heapq.heappop(h)
        if d > limit:
            break
        if d > dist.get(v, 1e18):
            continue
        for w, wd in adj[v]:
            nd = d + wd
            if nd < dist.get(w, 1e18) and nd <= limit:
                dist[w] = nd
                heapq.heappush(h, (nd, w))
    return dist


# ---------------------------------------------------------------- neighbourhoods in metres
nb_polys = []
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    nb_polys.append((p["name"], affine_transform(g, [MX, 0, 0, MY, -LON0 * MX, -LAT0 * MY])))

# ---------------------------------------------------------------- POI sources
unsnapped = {}
poi_by_cat = defaultdict(list)
for r in rows:
    cat = r["category_raw"]
    for label, key in SERVICES:
        if cat == key:
            try:
                poi_by_cat[label].append((float(r["lon"]), float(r["lat"])))
            except (TypeError, ValueError):
                pass

all_sources = sorted({n for v in poi_by_cat.values() for n in v})

iso_features = []
area_rows = {}
by_nb_total = defaultdict(float)

jobs = [(label, poi_by_cat[label]) for label, _ in SERVICES]
jobs.append(("همه خدمات", all_sources))

for label, pts in jobs:
    src_nodes = [n for n in (nearest_node(lon, lat) for lon, lat in pts) if n]
    print(f"{label}: {len(pts)} POI -> {len(src_nodes)} network nodes")
    if not src_nodes:
        continue
    unsnapped[label] = len(pts) - len({n for n in (nearest_node(lon, lat) for lon, lat in pts) if n})
    dist = dijkstra(set(src_nodes), 1200)
    for minutes, radius in MINUTES:
        lines_m = []
        for key, e in edges.items():
            if min(dist.get(e["a"], 1e18), dist.get(e["b"], 1e18)) <= radius:
                lines_m.append(LineString([to_m(*e["a"]), to_m(*e["b"])]))
        if not lines_m:
            continue
        poly_m = unary_union(lines_m).buffer(15.0).simplify(2.5)
        poly_deg = affine_transform(poly_m, [1 / MX, 0, 0, 1 / MY, LON0, LAT0])
        area_km2 = poly_m.area / 1e6
        iso_features.append({
            "type": "Feature",
            "geometry": mapping(poly_deg),
            "properties": {
                "service": label,
                "minutes": minutes,
                "walk_speed_m_per_min": SPEED,
                "reach_m": radius,
                "area_km2": round(area_km2, 2),
                "network_edges_used": len(lines_m),
                "sources": len(set(src_nodes)),
            },
        })
        for nb, g in nb_polys:
            try:
                inter = g.intersection(poly_m)
            except Exception:
                inter = g.buffer(0).intersection(poly_m.buffer(0))
            share = inter.area / g.area * 100 if g.area else 0.0
            row = area_rows.setdefault(nb, {"neighbourhood": nb})
            row[f"{label}_{minutes}min_pct"] = round(share, 1)
            if label == "همه خدمات":
                by_nb_total[(nb, minutes)] = round(share, 1)

json.dump({"type": "FeatureCollection", "features": iso_features},
          open("out/region17_isochrones.geojson", "w"), ensure_ascii=False)

cols = ["neighbourhood"]
for label, _ in SERVICES:
    cols += [f"{label}_{m}min_pct" for m, _r in MINUTES]
cols += [f"همه خدمات_{m}min_pct" for m, _r in MINUTES]
with open("out/region17_isochrone_areas.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in sorted(area_rows.values(), key=lambda r: r.get("همه خدمات_5min_pct", 0)):
        w.writerow(r)

best = max(iso_features, key=lambda f: f["properties"]["area_km2"])["properties"] if iso_features else {}
stats = {
    "walk_speed_m_per_min": SPEED,
    "reach_m": {str(m): r for m, r in MINUTES},
    "method": "دایکسترا روی همهٔ معابر قابل پیاده‌روی (بدون آزادراه و مسیر دوچرخه)؛ چند مبدأ؛ بافر ۱۵ متر",
    "graph_nodes": len(nodes),
    "graph_edges": len(edges),
    "isochrone_features": len(iso_features),
    "pois_not_snapped": unsnapped,
    "network_note": "شبکه معابر OSM کامل نیست؛ ایزوکرون‌ها نواری‌اند و پوشش را کم‌برآورد می‌کنند.",
    "largest": best,
    "coverage_5min_all_services": {
        r["neighbourhood"]: r.get("همه خدمات_5min_pct", 0) for r in area_rows.values()
    },
}
json.dump(stats, open("out/isochrone_stats.json", "w"), ensure_ascii=False, indent=1)

print("\n5-minute coverage, all services (weakest first):")
for r in sorted(area_rows.values(), key=lambda r: r.get("همه خدمات_5min_pct", 0))[:8]:
    print(f"  {r['neighbourhood']}: {r.get('همه خدمات_5min_pct', 0)}% in 5 min, "
          f"{r.get('همه خدمات_15min_pct', 0)}% in 15 min")
