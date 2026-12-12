"""Data completeness: phone, opening hours, website and name for region 17 services.

Two outputs:
- out/region17_completeness.csv  (per group and per neighbourhood)
- out/region17_contact_gaps.csv  (key services that lack phone or opening hours:
  the field-verification list)
Output stats: out/completeness_stats.json
"""
import csv
import json
from collections import Counter, defaultdict

rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))

SKIP_GROUPS = {"ساختمان و عارضه", "معابر و علائم ترافیکی", "سایر"}
KEY_CATS = {"school", "pharmacy", "clinic", "hospital", "doctors", "kindergarten",
            "university", "library", "park", "bakery", "supermarket", "bus_station"}
FIELDS = [("phone", lambda r: r["phone"] or r["mobile"] or r["contact:phone"]),
          ("opening_hours", lambda r: r["opening_hours"]),
          ("website", lambda r: r["website"] or r["contact:website"]),
          ("name", lambda r: r["name"])]

svc = [r for r in rows if r["group"] not in SKIP_GROUPS]


def summarize(group_rows, label_key, label_val):
    out = {"level": label_key, "value": label_val, "pois": len(group_rows)}
    for field, fn in FIELDS:
        n = sum(1 for r in group_rows if fn(r))
        out[f"with_{field}"] = n
        out[f"{field}_pct"] = round(n / len(group_rows) * 100, 1) if group_rows else 0
    return out


records = []
for g, n in Counter(r["group"] for r in svc).most_common():
    records.append(summarize([r for r in svc if r["group"] == g], "group", g))
for nb, n in Counter(r["neighbourhood"] or "(نامشخص)" for r in svc).most_common():
    records.append(summarize([r for r in svc if (r["neighbourhood"] or "(نامشخص)") == nb],
                             "neighbourhood", nb))
records.append(summarize(svc, "all", "همه خدمات"))

cols = ["level", "value", "pois", "with_phone", "phone_pct", "with_opening_hours",
        "opening_hours_pct", "with_website", "website_pct", "with_name", "name_pct"]
with open("out/region17_completeness.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in records:
        w.writerow(r)

# key-service gaps
gap_cols = ["name", "group", "category", "neighbourhood", "lat", "lon", "phone",
            "opening_hours", "website", "osm_id", "missing"]
gaps = []
for r in svc:
    if r["category_raw"] not in KEY_CATS:
        continue
    missing = []
    if not (r["phone"] or r["mobile"] or r["contact:phone"]):
        missing.append("تلفن")
    if not r["opening_hours"]:
        missing.append("ساعت کاری")
    if not r["name"]:
        missing.append("نام")
    if not missing:
        continue
    gaps.append({"name": r["name"], "group": r["group"], "category": r["category"],
                 "neighbourhood": r["neighbourhood"], "lat": r["lat"], "lon": r["lon"],
                 "phone": r["phone"] or r["mobile"] or r["contact:phone"],
                 "opening_hours": r["opening_hours"],
                 "website": r["website"] or r["contact:website"],
                 "osm_id": r["osm_id"], "missing": "، ".join(missing)})

gaps.sort(key=lambda r: (len(r["missing"].split("،")), r["group"]))
with open("out/region17_contact_gaps.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=gap_cols, extrasaction="ignore")
    w.writeheader()
    for r in gaps:
        w.writerow(r)

missing_counter = Counter()
for r in gaps:
    for m in r["missing"].split("، "):
        missing_counter[m] += 1

stats = {
    "services": len(svc),
    "all_pois": len(rows),
    "overall": records[-1],
    "by_group": [r for r in records if r["level"] == "group"],
    "by_neighbourhood": [r for r in records if r["level"] == "neighbourhood"],
    "key_service_gaps": len(gaps),
    "key_service_gaps_by_field": dict(missing_counter.most_common()),
    "key_service_gaps_by_group": dict(Counter(r["group"] for r in gaps).most_common()),
    "worst_neighbourhoods": sorted([r for r in records if r["level"] == "neighbourhood"],
                                   key=lambda r: r["phone_pct"])[:5],
}
json.dump(stats, open("out/completeness_stats.json", "w"), ensure_ascii=False, indent=1)

o = stats["overall"]
print(f"services: {len(svc)} | phone {o['phone_pct']}% | hours {o['opening_hours_pct']}% "
      f"| website {o['website_pct']}% | name {o['name_pct']}%")
print("key service gaps:", len(gaps), dict(missing_counter.most_common()))
print("\nWeakest groups by phone:")
for r in sorted(stats["by_group"], key=lambda r: r["phone_pct"])[:5]:
    print(f"  {r['value']}: {r['pois']} POI, phone {r['phone_pct']}%, hours {r['opening_hours_pct']}%")
