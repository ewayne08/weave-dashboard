import json

d = json.load(open("analysis.json"))
raw = json.load(open("raw_data.json"))

# Check Gilbert09
for e in d["top5"]:
    if e["login"] == "Gilbert09":
        print("=== Gilbert09 Detail ===")
        for k, v in e.items():
            if k != "avatar":
                print(f"  {k}: {v}")

# Check if Gilbert09 might be a bot
print("\n=== Bot check: Gilbert09 PRs in raw data ===")
gilbert_prs = [p for p in raw.get("prs", []) if p.get("user", {}).get("login") == "Gilbert09"]
print(f"  Total PRs: {len(gilbert_prs)}")
if gilbert_prs:
    # Check titles for bot patterns
    titles = [p.get("title", "") for p in gilbert_prs[:10]]
    for t in titles:
        print(f"  - {t[:80]}")

# Check review data completeness
print(f"\n=== Review Data ===")
print(f"  Reviews sampled (from analysis): {d['total_reviews_sampled']}")
reviews = raw.get("reviews", {})
print(f"  PRs with review data: {len(reviews)}")
total_reviews = sum(len(v) for v in reviews.values())
print(f"  Total individual reviews: {total_reviews}")

# Verify dashboard scores match analysis
print("\n=== Score Verification ===")
for e in d["top5"]:
    print(f"  {e['login']}: impact={e['impact_score']}, delivery={e['delivery_score']}, review={e['review_score']}, scope={e['scope_score']}, bug={e['bug_score']}, consistency={e['consistency_score']}")
    weighted = (e['delivery_score']*0.25 + e['review_score']*0.25 + e['scope_score']*0.20 + e['bug_score']*0.15 + e['consistency_score']*0.15)
    print(f"    Calculated: {weighted:.1f} vs stored: {e['impact_score']}")
