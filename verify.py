import json

d = json.load(open("analysis.json"))

print("=== TOP 5 from analysis.json ===")
for i, e in enumerate(d["top5"]):
    print(f"  {i+1}. {e['login']}: impact={e['impact_score']}, delivery={e['delivery_score']}, review={e['review_score']}, scope={e['scope_score']}, bug={e['bug_score']}, consistency={e['consistency_score']}")

print()
print("=== ALL RANKED (top 10) ===")
for i, e in enumerate(d["all_ranked"][:10]):
    print(f"  {i+1}. {e['login']}: impact={e['impact_score']}")

print()
print(f"Total contributors: {d['total_contributors']}")
print(f"Total PRs: {d['total_prs']}")
print(f"Total issues: {d['total_issues']}")
print(f"Period: {d['since']}")
print(f"Reviews sampled: {d['total_reviews_sampled']}")
