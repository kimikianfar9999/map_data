"""Pedestrian network centrality for region 17.

Builds an undirected graph from out/region17_walk.geojson and computes edge
betweenness (Brandes). High values mark walk segments used by many shortest paths:
bottlenecks and key connectors.
Output: out/region17_walk_centrality.geojson, out/region17_walk_centrality.csv,
out/walk_centrality_stats.json
"""
import csv
import json
import math
from collections import defaultdict, deque

from shapely import wkt
from shapely.geometry import Point, LineString, MultiLineString, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
walk_fc = json.load(open("out/region17_walk.geojson"))

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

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

adj = defaultdict(list)
edges = {}
names = {}
for f in walk_fc["features"]:
    p = f["properties"]
    g = f["geometry"]
    lines = []
    if g["type"] == "LineString":
        lines = [g["coordinates"]]
    elif g["type"] == "MultiLineString":
        lines = g["coordinates"]
    for coords in lines:
        for (x1, y1), (x2, y2) in zip(coords, coords[1:]):
            a = (round(x1, 6), round(y1, 6))
            b = (round(x2, 6), round(y2, 6))
            if a == b:
                continue
            key = tuple(sorted((a, b)))
            if key not in edges:
                edges[key] = {
                    "a": a, "b": b,
                    "length_m": round(math.hypot((b[0] - a[0]) * MX, (b[1] - a[1]) * MY), 1),
                    "name": p.get("name") or "",
                    "highway": p.get("highway") or "",
                }
            if not any(e[0] == b and e[1] == key for e in adj[a]):
                adj[a].append((b, key))
            if not any(e[0] == a and e[1] == key for e in adj[b]):
                adj[b].append((a, key))

nodes = list(adj.keys())
n = len(nodes)
print("walk graph nodes:", n, "edges:", len(edges))

# Brandes edge betweenness (unweighted, undirected)
CB = {k: 0.0 for k in edges}
for s in nodes:
    S = []
    P = {v: [] for v in nodes}
    sigma = {v: 0.0 for v in nodes}
    sigma[s] = 1.0
    d = {v: -1 for v in nodes}
    d[s] = 0
    Q = deque([s])
    while Q:
        v = Q.popleft()
        S.append(v)
        for w, e in adj[v]:
            if d[w] < 0:
                d[w] = d[v] + 1
                Q.append(w)
            if d[w] == d[v] + 1:
                sigma[w] += sigma[v]
                P[w].append((v, e))
    delta = {v: 0.0 for v in nodes}
    while S:
        w = S.pop()
        for v, e in P[w]:
            c = sigma[v] / sigma[w] * (1.0 + delta[w])
            CB[e] += c
            delta[v] += c

# undirected correction and normalisation
norm = (n - 1) * (n - 2) / 2 if n > 2 else 1
for k in CB:
    CB[k] = CB[k] / 2.0 / norm

items = sorted(edges.items(), key=lambda kv: -CB[kv[0]])
features = []
for k, e in items:
    a, b = e["a"], e["b"]
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    features.append({
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [list(a), list(b)]},
        "properties": {
            "name": e["name"],
            "highway": e["highway"],
            "length_m": e["length_m"],
            "betweenness": round(CB[k], 6),
            "neighbourhood": nb_of(*mid),
        },
    })
json.dump({"type": "FeatureCollection", "features": features},
          open("out/region17_walk_centrality.geojson", "w"), ensure_ascii=False)

with open("out/region17_walk_centrality.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh)
    w.writerow(["rank", "name", "highway", "neighbourhood", "length_m", "betweenness",
                "lon_a", "lat_a", "lon_b", "lat_b"])
    for i, (k, e) in enumerate(items, 1):
        a, b = e["a"], e["b"]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        w.writerow([i, e["name"], e["highway"], nb_of(*mid), e["length_m"],
                    round(CB[k], 6), a[0], a[1], b[0], b[1]])

by_nb = defaultdict(list)
for k, e in edges.items():
    a, b = e["a"], e["b"]
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    nb = nb_of(*mid)
    if nb:
        by_nb[nb].append(CB[k])

stats = {
    "nodes": n,
    "edges": len(edges),
    "top_edges": [{"name": f["properties"]["name"],
                   "highway": f["properties"]["highway"],
                   "neighbourhood": f["properties"]["neighbourhood"],
                   "length_m": f["properties"]["length_m"],
                   "betweenness": f["properties"]["betweenness"]}
                  for f in features[:10]],
    "top_named_edges": [{"name": f["properties"]["name"],
                   "highway": f["properties"]["highway"],
                   "neighbourhood": f["properties"]["neighbourhood"],
                   "length_m": f["properties"]["length_m"],
                   "betweenness": f["properties"]["betweenness"]}
                  for f in features if f["properties"]["name"]][:10],
    "by_neighbourhood": {
        nb: {"edges": len(v), "mean": round(sum(v) / len(v), 6), "max": round(max(v), 6)}
        for nb, v in sorted(by_nb.items(), key=lambda kv: -max(kv[1]))
    },
}
json.dump(stats, open("out/walk_centrality_stats.json", "w"), ensure_ascii=False, indent=1)

print("Top bottleneck edges:")
for f in features[:10]:
    p = f["properties"]
    print(f"  {p['neighbourhood']} {p['name'] or '(بی‌نام)'} ({p['highway']}): {p['betweenness']}")
