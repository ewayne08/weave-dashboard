import json
d = json.load(open("analysis.json"))
# Check who has max review_raw
all_r = d["all_ranked"]
all_r.sort(key=lambda x: x["review_score"], reverse=True)
print("Top 10 by review score:")
for e in all_r[:10]:
    print(f"  {e['login']}: review={e['review_score']} reviews_given={e['reviews_given']} areas={len(e['areas'])}")

print()
print("Top 10 by delivery:")
all_r.sort(key=lambda x: x["delivery_score"], reverse=True)
for e in all_r[:10]:
    print(f"  {e['login']}: delivery={e['delivery_score']} commits={e['commits']} prs={e['prs_authored']}")

print()
print("Check for bots in top 20:")
for e in d["all_ranked"]:
    if e["prs_authored"] > 50:
        print(f"  {e['login']}: {e['prs_authored']} PRs, {e['commits']} commits")
