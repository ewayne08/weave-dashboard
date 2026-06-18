"""
Collect GitHub data from PostHog/posthog for impact analysis.
Saves incrementally after each step. Skips steps with existing data.
"""

import requests
import json
import time
import os
import sys
from datetime import datetime, timedelta, timezone

REPO = "PostHog/posthog"
BASE = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
DATA_FILE = "raw_data.json"

headers = {"Accept": "application/vnd.github.v3+json"}
if TOKEN:
    headers["Authorization"] = f"token {TOKEN}"
    print("[OK] Authenticated (5000 req/hr)")
else:
    print("[WARN] No token - 60 req/hr.")

SINCE_DATE = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%d")
request_count = 0

def api_get(url, params=None, retries=3):
    global request_count
    request_count += 1
    try:
        r = requests.get(url, headers=headers, params=params, timeout=30)
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
        if retries > 0:
            print(f"  Connection error, retrying in 5s... ({retries} left)")
            time.sleep(5)
            return api_get(url, params, retries - 1)
        print(f"  Connection failed after retries: {e}")
        return None
    if r.status_code == 202:
        print("  Stats computing, waiting 3s...")
        time.sleep(3)
        return api_get(url, params, retries)
    if r.status_code == 403 and 'rate limit' in r.text.lower():
        print("RATE LIMITED - saving and stopping.")
        return None
    if r.status_code != 200:
        print(f"  HTTP {r.status_code}: {url}")
        return None
    return r

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return {"repo": REPO, "since": SINCE_DATE, "collected_at": datetime.now(timezone.utc).isoformat()}

def save_data(data):
    data["request_count"] = request_count
    data["last_updated"] = datetime.now(timezone.utc).isoformat()
    with open(DATA_FILE, "w") as f:
        json.dump(data, f)
    print(f"  [saved to {DATA_FILE}]")

def search_pages(query, max_pages=15):
    all_items = []
    page = 1
    while page <= max_pages:
        r = api_get(f"{BASE}/search/issues", {
            "q": query, "sort": "updated", "order": "desc",
            "per_page": 100, "page": page,
        })
        if r is None:
            break
        data = r.json()
        items = data.get("items", [])
        if not items:
            break
        all_items.extend(items)
        total = data.get("total_count", 0)
        print(f"  Page {page}: {len(items)} items (total: {total})")
        if len(all_items) >= total:
            break
        page += 1
        time.sleep(2)
    return all_items

def main():
    data = load_data()
    
    # Check rate limit
    r = api_get(f"{BASE}/rate_limit")
    if r:
        rl = r.json()["rate"]
        remaining = rl['remaining']
        print(f"Rate limit: {remaining}/{rl['limit']}")
        if remaining < 5:
            reset_in = rl['reset'] - time.time()
            print(f"Not enough budget. Resets in {reset_in/60:.0f} min")
            save_data(data)
            return
    
    # Step 1: Contributor stats
    if "contributor_stats" not in data or not data["contributor_stats"]:
        print("\n[1] Fetching contributor stats...")
        r = api_get(f"{BASE}/repos/{REPO}/stats/contributors")
        if r:
            raw = r.json()
            cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=90)).timestamp())
            stats = []
            for c in raw:
                author = c.get("author", {})
                login = author.get("login", "unknown")
                avatar = author.get("avatar_url", "")
                weeks = [w for w in c.get("weeks", []) if w["w"] >= cutoff_ts]
                total_c = sum(w["c"] for w in weeks)
                if total_c > 0:
                    stats.append({
                        "login": login, "avatar": avatar,
                        "commits": total_c,
                        "additions": sum(w["a"] for w in weeks),
                        "deletions": sum(w["d"] for w in weeks),
                        "weekly_data": [{"week": w["w"], "commits": w["c"], "additions": w["a"], "deletions": w["d"]} for w in weeks],
                        "active_weeks": sum(1 for w in weeks if w["c"] > 0),
                        "total_weeks": len(weeks),
                    })
            stats.sort(key=lambda x: x["commits"], reverse=True)
            data["contributor_stats"] = stats
            print(f"  {len(stats)} contributors")
            save_data(data)
    else:
        print(f"\n[1] Contributor stats: {len(data['contributor_stats'])} (cached)")
    
    # Step 2: Merged PRs
    if "merged_prs" not in data or not data["merged_prs"]:
        print("\n[2] Fetching merged PRs...")
        raw_prs = search_pages(f"repo:{REPO} is:pr is:merged merged:>={SINCE_DATE}")
        prs = []
        for pr in raw_prs:
            labels = [l["name"] for l in pr.get("labels", [])]
            prs.append({
                "number": pr["number"], "title": pr["title"],
                "user": pr.get("user", {}).get("login", ""),
                "created_at": pr.get("created_at"),
                "closed_at": pr.get("closed_at"),
                "labels": labels,
                "comments": pr.get("comments", 0),
                "body_length": len(pr.get("body", "") or ""),
            })
        data["merged_prs"] = prs
        print(f"  {len(prs)} merged PRs")
        save_data(data)
    else:
        print(f"\n[2] Merged PRs: {len(data['merged_prs'])} (cached)")
    
    # Step 3: Closed issues
    if "closed_issues" not in data or not data["closed_issues"]:
        print("\n[3] Fetching closed issues...")
        raw_iss = search_pages(f"repo:{REPO} is:issue is:closed closed:>={SINCE_DATE}")
        issues = []
        for iss in raw_iss:
            labels = [l["name"] for l in iss.get("labels", [])]
            created = iss.get("created_at", "")
            closed = iss.get("closed_at", "")
            ttc = None
            if created and closed:
                try:
                    c1 = datetime.fromisoformat(created.replace("Z", "+00:00"))
                    c2 = datetime.fromisoformat(closed.replace("Z", "+00:00"))
                    ttc = (c2 - c1).days
                except: pass
            issues.append({
                "number": iss["number"], "title": iss["title"],
                "user": iss.get("user", {}).get("login", ""),
                "assignee": iss.get("assignee", {}).get("login", "") if iss.get("assignee") else "",
                "closed_at": closed, "created_at": created,
                "labels": labels, "comments": iss.get("comments", 0),
                "time_to_close_days": ttc,
            })
        data["closed_issues"] = issues
        print(f"  {len(issues)} closed issues")
        save_data(data)
    else:
        print(f"\n[3] Closed issues: {len(data['closed_issues'])} (cached)")
    
    # Step 4: PR reviews
    if "pr_reviews" not in data or not data["pr_reviews"]:
        print("\n[4] Fetching PR reviews...")
        r = api_get(f"{BASE}/rate_limit")
        remaining = 30
        if r:
            remaining = r.json()["rate"]["remaining"]
        
        budget = min(200, len(data.get("merged_prs", [])), max(30, remaining - 5))
        print(f"  Budget: {budget} PRs (API remaining: {remaining})")
        
        reviews = {}
        for i, pr in enumerate(data.get("merged_prs", [])[:budget]):
            r = api_get(f"{BASE}/repos/{REPO}/pulls/{pr['number']}/reviews")
            if r is None:
                print(f"  Stopped at {i} PRs (rate limited or error)")
                break
            revs = r.json()
            reviews[str(pr["number"])] = [{
                "user": rev.get("user", {}).get("login", ""),
                "state": rev.get("state", ""),
                "body_length": len(rev.get("body", "") or ""),
                "submitted_at": rev.get("submitted_at"),
            } for rev in revs]
            if (i+1) % 10 == 0:
                print(f"  {i+1}/{budget} done")
                # Save incrementally every 10
                data["pr_reviews"] = reviews
                save_data(data)
            time.sleep(0.5)
        
        data["pr_reviews"] = reviews
        print(f"  Got reviews for {len(reviews)} PRs")
        save_data(data)
    else:
        print(f"\n[4] PR reviews: {len(data['pr_reviews'])} (cached)")
    
    # Summary
    print(f"\n{'='*50}")
    print(f"Data collection summary:")
    print(f"  Contributors: {len(data.get('contributor_stats', []))}")
    print(f"  Merged PRs: {len(data.get('merged_prs', []))}")
    print(f"  Closed issues: {len(data.get('closed_issues', []))}")
    print(f"  PR reviews: {len(data.get('pr_reviews', {}))}")
    print(f"  API requests this run: {request_count}")

if __name__ == "__main__":
    main()
