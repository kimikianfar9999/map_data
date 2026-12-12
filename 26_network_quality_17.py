"""Street network quality for region 17.

Builds an undirected graph from every OSM way in data/raw_roads.jsonl that touches
the district and reports:
- connectivity: components, largest component share, cycle rank (E - V + C)
- dead ends (degree 1 nodes): count, share of length, per neighbourhood
- unnamed street share per neighbourhood

Output: out/region17_network_quality.csv, out/network_quality_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import LineString, Point, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
roads = [json.loads(l) for l in open("data/raw_roads.jsonl")]

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

nb_polys = []
nb_area = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    nb_polys.append((p["name"], g))
    nb_area[p["name"]] = scale(g, xfact=MX, yfact=MY, origin=(0, 0)).area / 1e6


def nb_of(lon, lat):
    pt = Point(lon, lat)
    for name, g in nb_polys:
        if g.contains(pt):
            return name
    return ""


adj = defaultdict(set)
edge_len = {}
unnamed = {}
for r in roads:
    if r.get("highway") in ("cycleway",):
        pass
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
            if key in edge_len:
                continue
            edge_len[key] = math.hypot((b[0] - a[0]) * MX, (b[1] - a[1]) * MY)
            unnamed[key] = not (r.get("name") or r.get("name:en"))
            adj[a].add(b)
            adj[b].add(a)

nodes = list(adj)
print("street graph nodes:", len(nodes), "edges:", len(edge_len))

# connected components
comp = {}
cid = 0
for s in nodes:
    if s in comp:
        continue
    stack = [s]
    comp[s] = cid
    while stack:
        v = stack.pop()
        for w in adj[v]:
            if w not in comp:
                comp[w] = cid
                stack.append(w)
    cid += 1

sizes = Counter(comp.values())
largest = sizes.most_common(1)[0]
v = len(nodes)
e = len(edge_len)
cycles = e - v + cid

deg = {n: len(adj[n]) for n in nodes}
dead = [n for n in nodes if deg[n] == 1]

# dead-end length: edges that touch a dead-end node
dead_len = 0.0
dead_edges = 0
for key in edge_len:
    if deg[key[0]] == 1 or deg[key[1]] == 1:
        dead_len += edge_len[key]
        dead_edges += 1

# per neighbourhood
nb_nodes = Counter()
nb_dead = Counter()
nb_len = Counter()
nb_dead_len = Counter()
nb_edges = Counter()
nb_unnamed = Counter()
for key, L in edge_len.items():
    mid = ((key[0][0] + key[1][0]) / 2, (key[0][1] + key[1][1]) / 2)
    nb = nb_of(*mid)
    if not nb:
        continue
    nb_len[nb] += L
    nb_edges[nb] += 1
    if unnamed[key]:
        nb_unnamed[nb] += 1
    if deg[key[0]] == 1 or deg[key[1]] == 1:
        nb_dead_len[nb] += L
for n in nodes:
    nb = nb_of(*n)
    if not nb:
        continue
    nb_nodes[nb] += 1
    if deg[n] == 1:
        nb_dead[nb] += 1

records = []
for nb in nb_nodes:
    L = nb_len.get(nb, 0) / 1000
    a = nb_area.get(nb, 0)
    records.append({
        "neighbourhood": nb,
        "nodes": nb_nodes[nb],
        "dead_end_nodes": nb_dead[nb],
        "dead_end_per_km2": round(nb_dead[nb] / a, 1) if a else 0,
        "dead_end_length_m": round(nb_dead_len.get(nb, 0)),
        "dead_end_length_pct": round(nb_dead_len.get(nb, 0) / nb_len[nb] * 100, 1) if nb_len[nb] else 0,
        "street_km": round(L, 2),
        "street_km_per_km2": round(L / a, 2) if a else 0,
        "unnamed_edges_pct": round(nb_unnamed.get(nb, 0) / nb_edges[nb] * 100, 1) if nb_edges[nb] else 0,
        "mean_degree": round(sum(deg[n] for n in nodes if nb_of(*n) == nb) / nb_nodes[nb], 2)
        if nb_nodes[nb] else 0,
    })

records.sort(key=lambda r: -r["dead_end_length_pct"])
with open("out/region17_network_quality.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
    w.writeheader()
    for r in records:
        w.writerow(r)

total_len = sum(edge_len.values())
stats = {
    "nodes": v,
    "edges": e,
    "components": cid,
    "largest_component_nodes": largest[1],
    "largest_component_pct": round(largest[1] / v * 100, 1) if v else 0,
    "cycle_rank": cycles,
    "mean_degree": round(sum(deg.values()) / v, 2) if v else 0,
    "mean_edge_length_m": round(total_len / e, 1) if e else 0,
    "street_km": round(total_len / 1000, 1),
    "dead_end_nodes": len(dead),
    "dead_end_pct_of_nodes": round(len(dead) / v * 100, 1) if v else 0,
    "dead_end_edges": dead_edges,
    "dead_end_length_km": round(dead_len / 1000, 2),
    "dead_end_length_pct": round(dead_len / total_len * 100, 1) if total_len else 0,
    "unnamed_edges": sum(1 for k in edge_len if unnamed[k]),
    "unnamed_edges_pct": round(sum(1 for k in edge_len if unnamed[k]) / e * 100, 1) if e else 0,
    "by_neighbourhood": records,
    "worst_dead_ends": records[:5],
    "note": "شبکه از مختصات گره‌های OSM ساخته شده است؛ گره درجه ۱ بن‌بست شمرده می‌شود.",
}
json.dump(stats, open("out/network_quality_stats.json", "w"), ensure_ascii=False, indent=1)

print(f"nodes {v} edges {e} components {cid} largest {stats['largest_component_pct']}% "
      f"cycles {cycles} mean degree {stats['mean_degree']}")
print(f"dead ends: {len(dead)} ({stats['dead_end_pct_of_nodes']}% of nodes, "
      f"{stats['dead_end_length_pct']}% of length)")
print("\nNeighbourhoods by dead-end share of length:")
for r in records[:6]:
    print(f"  {r['neighbourhood']}: {r['dead_end_length_pct']}% dead-end length, "
          f"{r['dead_end_per_km2']}/km2, unnamed {r['unnamed_edges_pct']}%")
