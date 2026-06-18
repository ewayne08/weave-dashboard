"""
Analyze PostHog GitHub data and compute engineer impact scores.

IMPACT MODEL — "Signal"
We measure impact across 5 dimensions, each capturing a different facet
of engineering contribution that goes beyond vanity metrics.

1. DELIVERY (25%) — Shipping completed work consistently
2. REVIEW INFLUENCE (25%) — Shaping the codebase through others' work  
3. SCOPE & BREADTH (20%) — Working across different areas
4. BUG RESOLUTION (15%) — The unglamorous but critical work
5. CONSISTENCY (15%) — Sustained contribution over time
"""

import json
import math
from collections import defaultdict, Counter
from datetime import datetime, timezone

BOT_PATTERNS = ["bot", "[bot]", "dependabot", "github-actions", "posthog-bot", 
                "codecov", "greptile", "stamphog", "graphite", "mendral", 
                "chatgpt", "tests-posthog", "veria-ai", "claude"]

def is_bot(login):
    login_lower = login.lower()
    return any(b in login_lower for b in BOT_PATTERNS)

def load_data():
    with open("raw_data.json") as f:
        return json.load(f)

def analyze(data):
    contributors = data.get("contributor_stats", [])
    prs = data.get("merged_prs", [])
    issues = data.get("closed_issues", [])
    reviews_data = data.get("pr_reviews", {})
    
    # Build PR author lookup
    pr_author_map = {str(p["number"]): p["user"] for p in prs}
    
    # Build per-engineer profiles (filter bots early)
    engineers = {}
    for c in contributors:
        login = c["login"]
        if is_bot(login):
            continue
        engineers[login] = {
            "login": login,
            "avatar": c.get("avatar", ""),
            "commits": c["commits"],
            "additions": c["additions"],
            "deletions": c["deletions"],
            "active_weeks": c["active_weeks"],
            "total_weeks": c["total_weeks"],
            "weekly_data": c.get("weekly_data", []),
            "prs_authored": 0,
            "pr_titles": [],
            "pr_labels": [],
            "reviews_given": 0,
            "substantive_reviews": 0,
            "unique_authors_reviewed": set(),
            "bugs_fixed": 0,
            "issues_closed": 0,
            "issue_ages": [],
        }
    
    # Count PRs per engineer
    for pr in prs:
        user = pr["user"]
        if user in engineers:
            engineers[user]["prs_authored"] += 1
            engineers[user]["pr_titles"].append(pr["title"])
            engineers[user]["pr_labels"].extend(pr.get("labels", []))
    
    # Count reviews (only human reviewers)
    for pr_num, revs in reviews_data.items():
        pr_author = pr_author_map.get(str(pr_num), "")
        for rev in revs:
            reviewer = rev.get("user", "")
            if not reviewer or is_bot(reviewer):
                continue
            if reviewer not in engineers:
                continue
            # Don't count self-reviews
            if reviewer == pr_author:
                continue
            engineers[reviewer]["reviews_given"] += 1
            if rev.get("body_length", 0) > 50:
                engineers[reviewer]["substantive_reviews"] += 1
            if pr_author:
                engineers[reviewer]["unique_authors_reviewed"].add(pr_author)
    
    # Count issues/bugs
    for iss in issues:
        assignee = iss.get("assignee", "")
        user = iss.get("user", "")
        credit_to = assignee if assignee and assignee in engineers else (user if user in engineers else "")
        
        if credit_to and credit_to in engineers:
            engineers[credit_to]["issues_closed"] += 1
            is_bug = any("bug" in l.lower() for l in iss.get("labels", []))
            if is_bug:
                engineers[credit_to]["bugs_fixed"] += 1
            if iss.get("time_to_close_days") is not None:
                engineers[credit_to]["issue_ages"].append(iss["time_to_close_days"])
    
    # ===== COMPUTE DIMENSION SCORES =====
    for login, eng in engineers.items():
        # 1. DELIVERY — log(commits) * active_ratio * log(prs + 1)
        commit_factor = math.log(eng["commits"] + 1)
        active_ratio = eng["active_weeks"] / max(eng["total_weeks"], 1)
        pr_factor = math.log(eng["prs_authored"] + 1)
        eng["delivery_raw"] = commit_factor * active_ratio * pr_factor
        
        # 2. REVIEW INFLUENCE — reviews * (1 + substantive_ratio * 0.5) * log(unique_authors + 1)
        review_count = eng["reviews_given"]
        sub_ratio = eng["substantive_reviews"] / max(review_count, 1)
        substantive_bonus = 1 + sub_ratio * 0.5
        author_breadth = len(eng["unique_authors_reviewed"])
        eng["review_raw"] = review_count * substantive_bonus * math.log(author_breadth + 1)
        
        # 3. SCOPE & BREADTH — areas touched
        areas = set()
        area_keywords = {
            "frontend": ["frontend", "ui", "css", "react", "component", "toolbar", "sidebar", "modal", "button", "layout", "design", "notebook"],
            "backend": ["backend", "api", "endpoint", "server", "django", "query", "database", "migration", "celery", "async"],
            "pipeline": ["pipeline", "kafka", "clickhouse", "ingestion", "event", "capture", "batch", "hogql", "hog"],
            "infra": ["infra", "docker", "k8s", "kubernetes", "deploy", "ci", "cd", "terraform", "helm", "monitoring", "sentry"],
            "data": ["analytics", "insight", "dashboard", "chart", "graph", "trend", "funnel", "retention", "cohort", "query"],
            "testing": ["test", "spec", "fixture", "mock", "e2e", "cypress", "playwright", "storybook", "flaky"],
            "docs": ["doc", "readme", "changelog", "guide", "tutorial"],
            "feature-flags": ["flag", "feature flag", "experiment", "variant", "rollout", "survey"],
            "session-replay": ["session", "replay", "recording", "rrweb", "snapshot"],
        }
        
        for title in eng["pr_titles"]:
            title_lower = title.lower()
            for area, keywords in area_keywords.items():
                if any(kw in title_lower for kw in keywords):
                    areas.add(area)
        for label in eng["pr_labels"]:
            label_lower = label.lower()
            for area, keywords in area_keywords.items():
                if any(kw in label_lower for kw in keywords):
                    areas.add(area)
        
        eng["areas"] = sorted(list(areas))
        eng["scope_raw"] = len(areas)
        
        # 4. BUG RESOLUTION
        avg_age = sum(eng["issue_ages"]) / max(len(eng["issue_ages"]), 1) if eng["issue_ages"] else 0
        age_bonus = 1 + math.log(avg_age + 1) * 0.3
        eng["bug_raw"] = eng["bugs_fixed"] * age_bonus + eng["issues_closed"] * 0.3
        
        # 5. CONSISTENCY — active weeks ratio * streak bonus
        weekly = eng.get("weekly_data", [])
        max_streak = 0
        current_streak = 0
        for w in sorted(weekly, key=lambda x: x["week"]):
            if w["commits"] > 0:
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 0
        eng["consistency_raw"] = active_ratio * (1 + math.log(max_streak + 1) * 0.2)
        eng["max_streak"] = max_streak
    
    # ===== NORMALIZE SCORES =====
    # Use percentile-based normalization: score = (rank / total) * 100
    # This prevents one outlier from compressing everyone else
    dims = ["delivery_raw", "review_raw", "scope_raw", "bug_raw", "consistency_raw"]
    dim_names = ["delivery_score", "review_score", "scope_score", "bug_score", "consistency_score"]
    
    for dim, dim_name in zip(dims, dim_names):
        vals = [(login, eng[dim]) for login, eng in engineers.items()]
        vals.sort(key=lambda x: x[1])
        n = len(vals)
        for rank, (login, _) in enumerate(vals):
            # Percentile score: 0 to 100
            engineers[login][dim_name] = round((rank / max(n - 1, 1)) * 100, 1)
    
    # Compute composite
    for eng in engineers.values():
        eng["impact_score"] = round(
            eng["delivery_score"] * 0.25 +
            eng["review_score"] * 0.25 +
            eng["scope_score"] * 0.20 +
            eng["bug_score"] * 0.15 +
            eng["consistency_score"] * 0.15,
            1
        )
    
    # Convert sets to lists
    for eng in engineers.values():
        eng["unique_authors_reviewed"] = list(eng["unique_authors_reviewed"])
    
    # Rank and select top 5
    ranked = sorted(engineers.values(), key=lambda x: x["impact_score"], reverse=True)
    top5 = ranked[:5]
    
    # Print results
    print(f"\nTOP 5 MOST IMPACTFUL ENGINEERS (PostHog, last 90 days)")
    print(f"{'='*70}")
    for i, eng in enumerate(top5):
        print(f"\n#{i+1} {eng['login']} (Impact: {eng['impact_score']})")
        print(f"   Delivery: {eng['delivery_score']}  Review: {eng['review_score']}  "
              f"Scope: {eng['scope_score']}  Bugs: {eng['bug_score']}  "
              f"Consistency: {eng['consistency_score']}")
        print(f"   {eng['commits']} commits, {eng['prs_authored']} PRs, "
              f"{eng['reviews_given']} reviews, {eng['bugs_fixed']} bugs fixed")
        print(f"   Areas: {', '.join(eng['areas']) if eng['areas'] else 'N/A'}")
        print(f"   Active {eng['active_weeks']}/{eng['total_weeks']} weeks, "
              f"streak: {eng['max_streak']}w")
    
    # ===== GENERATE EXPLANATIONS =====
    # For each top 5 engineer, generate a human-readable "why they're impactful" summary
    for eng in top5:
        reasons = []
        if eng["delivery_score"] >= 80:
            reasons.append(f"Top-tier delivery: {eng['prs_authored']} PRs merged across {eng['commits']} commits")
        elif eng["delivery_score"] >= 60:
            reasons.append(f"Strong delivery: {eng['prs_authored']} PRs and {eng['commits']} commits")
        
        if eng["review_score"] >= 70:
            reasons.append(f"Major reviewer: {eng['reviews_given']} reviews across {len(eng['unique_authors_reviewed'])} teammates")
        elif eng["review_score"] >= 40:
            reasons.append(f"Active reviewer: {eng['reviews_given']} reviews")
        
        if eng["scope_score"] >= 80:
            reasons.append(f"Broad scope: works across {len(eng['areas'])} areas ({', '.join(eng['areas'][:4])}...)")
        
        if eng["bug_score"] >= 60:
            reasons.append(f"Bug hunter: {eng['bugs_fixed']} bugs fixed, {eng['issues_closed']} issues closed")
        
        if eng["consistency_score"] >= 80:
            reasons.append(f"Highly consistent: active {eng['active_weeks']}/{eng['total_weeks']} weeks, {eng['max_streak']}w streak")
        
        eng["impact_summary"] = ". ".join(reasons) + "." if reasons else "Balanced contributor across multiple dimensions."
    
    # Save
    output = {
        "since": data.get("since"),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "total_contributors": len(ranked),
        "total_prs": len(prs),
        "total_issues": len(issues),
        "total_reviews_sampled": len(reviews_data),
        "top5": [{k: v for k, v in e.items() 
                  if k not in ["weekly_data", "pr_titles", "pr_labels", "reviews_detailed", "issue_ages"]} 
                 for e in top5],
        "all_ranked": [{
            "login": e["login"], "avatar": e["avatar"],
            "impact_score": e["impact_score"],
            "delivery_score": e["delivery_score"],
            "review_score": e["review_score"],
            "scope_score": e["scope_score"],
            "bug_score": e["bug_score"],
            "consistency_score": e["consistency_score"],
            "commits": e["commits"], "prs_authored": e["prs_authored"],
            "reviews_given": e["reviews_given"], "areas": e["areas"],
            "active_weeks": e["active_weeks"], "total_weeks": e["total_weeks"],
            "max_streak": e["max_streak"],
            "bugs_fixed": e["bugs_fixed"], "issues_closed": e["issues_closed"],
        } for e in ranked[:20]],
        "top5_weekly": [{"login": e["login"], "weekly_data": e.get("weekly_data", [])} for e in top5],
        "methodology": {
            "delivery": {
                "weight": 0.25,
                "description": "Log-scaled commits x active-weeks ratio x PR count. Rewards shipping completed units of work consistently, not code volume.",
            },
            "review_influence": {
                "weight": 0.25,
                "description": "Reviews given x substantive-review bonus x unique authors reviewed. Rewards detailed cross-team code review, not rubber stamps.",
            },
            "scope_breadth": {
                "weight": 0.20,
                "description": "Distinct codebase areas touched (frontend, backend, pipeline, infra, data, etc). Cross-cutting engineers have broader context.",
            },
            "bug_resolution": {
                "weight": 0.15,
                "description": "Bugs fixed x issue-age bonus + issues closed. Older bugs get more credit because they're harder. The unglamorous but essential work.",
            },
            "consistency": {
                "weight": 0.15,
                "description": "Active-weeks ratio x streak bonus. Sustained contribution compounds. A 10-week streak beats two scattered 5-week bursts.",
            }
        }
    }
    
    with open("analysis.json", "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"\nAnalysis saved to analysis.json")
    return output

if __name__ == "__main__":
    data = load_data()
    analyze(data)
