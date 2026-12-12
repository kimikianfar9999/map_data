"""Access equity index for region 17.

Combines three things per neighbourhood:
- need: population (data.tehran.ir, ~1395)
- coverage: share of area within 400 m of school, pharmacy, park, bakery
  (out/access.json any_pct_400)
- supply per person: services per 1000 people (out/region17_percapita.csv)

priority = 0.40 * coverage deficit + 0.30 * per-capita deficit + 0.30 * population share
Also computes the population-weighted Gini of services per 1000 people.

Capacity: only 1 facility in OSM has a capacity/beds tag, so facility counts are
used as a capacity proxy. This is stated in the output.
Output: out/region17_equity.csv, out/equity_stats.json
"""
import csv
import json

access = json.load(open("out/access.json"))
iso_rows = list(csv.DictReader(open("out/region17_isochrone_areas.csv", encoding="utf-8-sig")))
iso_by = {r["neighbourhood"]: r for r in iso_rows}
pc_rows = list(csv.DictReader(open("out/region17_percapita.csv", encoding="utf-8-sig")))
gap_rows = list(csv.DictReader(open("out/region17_gap.csv", encoding="utf-8-sig")))
gap_by = {r["neighbourhood"]: r for r in gap_rows}

access_by = {r["area"]: r for r in access["rows"]}

total_pop = sum(int(r["population"]) for r in pc_rows)
total_svc = sum(int(r["service_pois"]) for r in pc_rows)
per1000 = [int(r["service_pois"]) / int(r["population"]) * 1000 for r in pc_rows]
ordered = sorted(per1000)
median_pc = ordered[len(ordered) // 2]


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


records = []
for r in pc_rows:
    nb = r["neighbourhood"]
    pop = int(r["population"])
    svc = int(r["service_pois"])
    a = access_by.get(nb, {})
    cov400 = fnum(a.get("any_pct_400"))
    cov800 = fnum(a.get("any_pct_800"))
    iso5 = fnum(iso_by.get(nb, {}).get("همه خدمات_5min_pct"))
    p1000 = svc / pop * 1000 if pop else 0.0
    cov_deficit = (100 - iso5) / 100
    pc_deficit = max(0.0, (median_pc - p1000) / median_pc) if median_pc else 0.0
    pop_share = pop / total_pop if total_pop else 0.0
    priority = 100 * (0.40 * cov_deficit + 0.30 * pc_deficit + 0.30 * pop_share)
    records.append({
        "neighbourhood": nb,
        "population": pop,
        "population_share_pct": round(pop_share * 100, 1),
        "service_pois": svc,
        "service_share_pct": round(svc / total_svc * 100, 1) if total_svc else 0,
        "service_per_1000": round(p1000, 1),
        "coverage_400_pct": cov400,
        "coverage_800_pct": cov800,
        "isochrone_5min_pct": iso5,
        "coverage_deficit": round(cov_deficit, 3),
        "percapita_deficit": round(pc_deficit, 3),
        "priority_score": round(priority, 1),
        "services_to_median": round(max(0.0, (median_pc - p1000) / 1000 * pop), 1),
        "gap_score": gap_by.get(nb, {}).get("gap_score", ""),
    })

records.sort(key=lambda r: -r["priority_score"])
cols = list(records[0].keys())
with open("out/region17_equity.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in records:
        w.writerow(r)

# population-weighted Gini of services per 1000 people
pairs = sorted(zip(per1000, [int(r["population"]) for r in pc_rows]))
cum_p = 0.0
cum_sp = 0.0
gini_num = 0.0
for value, pop in pairs:
    cum_p += pop
    cum_sp += value * pop
    gini_num += pop * (cum_p / total_pop)  # placeholder to keep shape clear
# standard weighted Gini: 1 - sum(p_i * (cum_share_prev + cum_share_i)) / total
cum_share_prev = 0.0
gini = 0.0
for value, pop in pairs:
    share = value * pop / cum_sp if cum_sp else 0
    gini += (pop / total_pop) * (2 * cum_share_prev + share)
    cum_share_prev += share
gini = 1 - gini

stats = {
    "method": {
        "priority_score": "0.40*coverage_deficit + 0.30*percapita_deficit + 0.30*population_share",
        "coverage": "سهم مساحت محله در ۵ دقیقه پیاده (شبکهٔ معابر) تا نزدیک‌ترین مدرسه/داروخانه/پارک/نانوایی",
        "capacity_note": "فقط ۱ رکورد در OSM برچسب ظرفیت یا تخت دارد؛ تعداد خدمت جانشین ظرفیت است.",
    },
    "neighbourhoods": len(records),
    "total_population": total_pop,
    "total_services": total_svc,
    "median_service_per_1000": round(median_pc, 1),
    "services_per_1000_range": [round(min(per1000), 1), round(max(per1000), 1)],
    "gini_service_per_1000": round(gini, 3),
    "top_priority": records[:5],
    "lowest_priority": records[-4:],
}
json.dump(stats, open("out/equity_stats.json", "w"), ensure_ascii=False, indent=1)

print("median service/1000:", round(median_pc, 1), "Gini:", round(gini, 3))
print("\nPriority (highest first):")
for r in records[:8]:
    print(f"  {r['neighbourhood']}: priority={r['priority_score']} pop_share={r['population_share_pct']}% "
          f"svc/1000={r['service_per_1000']} iso5={r['isochrone_5min_pct']}% "
          f"needed={r['services_to_median']}")
