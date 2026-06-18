"""Fetch reviews for PRs we don't have yet. Faster: no sleep, save every 50."""
import requests, json, time, os

TOKEN = os.environ.get("GITHUB_TOKEN")
headers = {"Accept": "application/vnd.github.v3+json", "Authorization": f"token {TOKEN}"}
REPO = "PostHog/posthog"
BASE = "https://api.github.com"

d = json.load(open("raw_data.json"))
existing = set(d.get("pr_reviews", {}).keys())
prs = d["merged_prs"]
todo = [p for p in prs if str(p["number"]) not in existing]
print(f"Need reviews for {len(todo)} more PRs (have {len(existing)})")

reviews = dict(d.get("pr_reviews", {}))
errors = 0
for i, pr in enumerate(todo[:400]):
    try:
        r = requests.get(f"{BASE}/repos/{REPO}/pulls/{pr['number']}/reviews",
                        headers=headers, timeout=15)
        if r.status_code == 200:
            revs = r.json()
            reviews[str(pr["number"])] = [{
                "user": rev.get("user", {}).get("login", ""),
                "state": rev.get("state", ""),
                "body_length": len(rev.get("body", "") or ""),
                "submitted_at": rev.get("submitted_at"),
            } for rev in revs]
        else:
            errors += 1
            if errors > 5:
                print(f"Too many errors, stopping at {i}")
                break
    except Exception as e:
        errors += 1
        if errors > 5:
            break
        time.sleep(2)
    
    if (i+1) % 50 == 0:
        d["pr_reviews"] = reviews
        json.dump(d, open("raw_data.json", "w"))
        print(f"  {i+1}/{len(todo)} done (total reviews: {len(reviews)})")

d["pr_reviews"] = reviews
json.dump(d, open("raw_data.json", "w"))
print(f"\nDone: {len(reviews)} total PR reviews saved")
