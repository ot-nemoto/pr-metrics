#!/usr/bin/env python3
"""PR metrics extractor

Usage: python pr_metrics.py --author username [--owner org] [--repo name] [--output out.csv]
"""

import argparse
import json
import os
import random
import sys
import time

import requests
from dateutil import parser as dateparser

GITHUB_API = "https://api.github.com"


def get_token():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print(
            "Please set GITHUB_TOKEN environment variable (personal access token).",
            file=sys.stderr,
        )
        sys.exit(1)
    return token


def req(path, token, params=None, max_retries=5, timeout=30):
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
    }
    url = GITHUB_API + path
    # Exponential backoff with jitter for transient errors (5xx, network issues)
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=timeout)
        except requests.exceptions.RequestException as e:
            if attempt == max_retries:
                raise SystemExit(f"Request failed after {attempt} attempts: {e}")
            sleep = (2 ** (attempt - 1)) + random.random()
            print(
                f"Request error: {e}. Retrying in {sleep:.1f}s ({attempt}/{max_retries})...",
                file=sys.stderr,
            )
            time.sleep(sleep)
            continue

        # Server-side errors: retry
        if resp.status_code >= 500:
            if attempt == max_retries:
                raise SystemExit(f"GitHub API error {resp.status_code}: {resp.text}")
            sleep = (2 ** (attempt - 1)) + random.random()
            print(
                f"GitHub API server error {resp.status_code}. Retrying in {sleep:.1f}s ({attempt}/{max_retries})...",
                file=sys.stderr,
            )
            time.sleep(sleep)
            continue

        # Rate limit handling: if we hit rate limit, wait until reset and retry
        if resp.status_code == 403 and resp.headers.get("X-RateLimit-Remaining") == "0":
            reset = int(resp.headers.get("X-RateLimit-Reset", "0"))
            wait = max(0, reset - int(time.time())) + 5
            print(
                f"Rate limit exceeded. Sleeping {wait}s until reset...", file=sys.stderr
            )
            time.sleep(wait)
            continue

        if resp.status_code >= 400:
            raise SystemExit(f"GitHub API error {resp.status_code}: {resp.text}")

        return resp

    # Should not reach here, but keep for safety
    raise SystemExit("Failed to get a valid response from GitHub API")


def paginate(path, token, params=None):
    page = 1
    params = params.copy() if params else {}
    while True:
        params.update({"per_page": 100, "page": page})
        resp = req(path, token, params=params)
        data = resp.json()
        if not isinstance(data, list):
            break
        if not data:
            break
        for item in data:
            yield item
        page += 1


def list_prs_by_author(author, token, owner=None, repo=None, labels=None):
    # Use search API to find PRs by author. If owner/repo provided, scope the search.
    q = f"is:pr author:{author}"
    if owner and repo:
        q += f" repo:{owner}/{repo}"
    elif owner:
        q += f" org:{owner}"
    if labels:
        # GitHub search: multiple label: qualifiers are ANDed
        for lab in labels:
            q += f' label:"{lab}"'

    params = {"q": q, "per_page": 100}
    page = 1
    results = []
    while True:
        params["page"] = page
        resp = req("/search/issues", token, params=params)
        body = resp.json()
        items = body.get("items", [])
        results.extend(items)
        if "next" not in resp.links:
            break
        page += 1
    # Convert search items to standard PR endpoint URLs
    prs = []
    for it in results:
        # item has pull_request.url which is API URL
        pr_api = it.get("pull_request", {}).get("url")
        if pr_api:
            prs.append(pr_api.replace(GITHUB_API, ""))
    return prs


def fetch_pr_details(pr_api_path, token):
    # pr_api_path like /repos/owner/repo/pulls/123
    resp = req(pr_api_path, token)
    return resp.json()


def fetch_comments_count(pr_api_path, token, exclude_author=None):
    # review comments (inline) and issue comments
    # review comments: /repos/{owner}/{repo}/pulls/{pull_number}/comments
    # issue comments: /repos/{owner}/{repo}/issues/{issue_number}/comments
    parts = pr_api_path.split("/")
    # expected ['', 'repos', 'owner', 'repo', 'pulls', '123']
    if len(parts) < 6:
        return 0, 0
    owner = parts[2]
    repo = parts[3]
    number = parts[5]

    review_comments = 0
    issue_comments = 0

    # paginate review comments (inline)
    for c in paginate(f"/repos/{owner}/{repo}/pulls/{number}/comments", token):
        if exclude_author and c.get("user", {}).get("login") == exclude_author:
            continue
        review_comments += 1

    # paginate issue comments
    for c in paginate(f"/repos/{owner}/{repo}/issues/{number}/comments", token):
        if exclude_author and c.get("user", {}).get("login") == exclude_author:
            continue
        issue_comments += 1

    return review_comments, issue_comments


def fetch_reviews(pr_api_path, token, exclude_author=None):
    parts = pr_api_path.split("/")
    owner = parts[2]
    repo = parts[3]
    number = parts[5]
    reviews = []
    for r in paginate(f"/repos/{owner}/{repo}/pulls/{number}/reviews", token):
        if exclude_author and r.get("user", {}).get("login") == exclude_author:
            continue
        reviews.append(r)
    return reviews


def compute_metrics(
    pr_api_paths, token, exclude_author_comments=False, aggregate_by_reviewer=False
):
    rows = []
    reviewer_map = {}
    for p in pr_api_paths:
        details = fetch_pr_details(p, token)
        created_at = (
            dateparser.parse(details.get("created_at"))
            if details.get("created_at")
            else None
        )
        closed_at = (
            dateparser.parse(details.get("closed_at"))
            if details.get("closed_at")
            else None
        )
        merged = details.get("merged", False)
        title = details.get("title")
        number = details.get("number")
        html_url = details.get("html_url")
        author_login = details.get("user", {}).get("login")
        review_comments, issue_comments = fetch_comments_count(
            p, token, exclude_author=(author_login if exclude_author_comments else None)
        )
        reviews = fetch_reviews(
            p, token, exclude_author=(author_login if exclude_author_comments else None)
        )
        review_count = len(reviews)
        change_request_count = sum(
            1 for r in reviews if r.get("state") == "CHANGES_REQUESTED"
        )

        row = {
            "number": number,
            "title": title,
            "url": html_url,
            "created_at": created_at.isoformat() if created_at else None,
            "closed_at": closed_at.isoformat() if closed_at else None,
            "merged": merged,
            "review_comments": review_comments,
            "issue_comments": issue_comments,
            "reviews": review_count,
            "change_requests": change_request_count,
        }
        rows.append(row)

        if aggregate_by_reviewer:
            # Count review objects and change requests per reviewer
            reviewers_seen = set()
            for r in reviews:
                user = r.get("user", {}).get("login")
                if not user:
                    continue
                if user not in reviewer_map:
                    reviewer_map[user] = {
                        "reviews": 0,
                        "change_requests": 0,
                        "review_comments": 0,
                        "issue_comments": 0,
                        "prs_reviewed": 0,
                    }
                reviewer_map[user]["reviews"] += 1
                if r.get("state") == "CHANGES_REQUESTED":
                    reviewer_map[user]["change_requests"] += 1
                if user not in reviewers_seen:
                    reviewer_map[user]["prs_reviewed"] += 1
                    reviewers_seen.add(user)

            # Count inline review comments per reviewer
            parts = p.split("/")
            owner = parts[2]
            repo = parts[3]
            number = parts[5]
            for c in paginate(f"/repos/{owner}/{repo}/pulls/{number}/comments", token):
                user = c.get("user", {}).get("login")
                if exclude_author_comments and user == author_login:
                    continue
                if not user:
                    continue
                if user not in reviewer_map:
                    reviewer_map[user] = {
                        "reviews": 0,
                        "change_requests": 0,
                        "review_comments": 0,
                        "issue_comments": 0,
                        "prs_reviewed": 0,
                    }
                reviewer_map[user]["review_comments"] += 1

            # Count issue comments per reviewer
            for c in paginate(f"/repos/{owner}/{repo}/issues/{number}/comments", token):
                user = c.get("user", {}).get("login")
                if exclude_author_comments and user == author_login:
                    continue
                if not user:
                    continue
                if user not in reviewer_map:
                    reviewer_map[user] = {
                        "reviews": 0,
                        "change_requests": 0,
                        "review_comments": 0,
                        "issue_comments": 0,
                        "prs_reviewed": 0,
                    }
                reviewer_map[user]["issue_comments"] += 1

    return rows, reviewer_map


def aggregate(rows, reviewer_map=None):
    total = len(rows)
    total_review_comments = sum(r["review_comments"] for r in rows)
    total_issue_comments = sum(r["issue_comments"] for r in rows)
    total_reviews = sum(r["reviews"] for r in rows)
    total_change_requests = sum(r["change_requests"] for r in rows)
    avg_review_comments = total_review_comments / total if total else 0
    avg_reviews = total_reviews / total if total else 0
    change_request_rate = total_change_requests / total if total else 0
    result = {
        "total_prs": total,
        "total_review_comments": total_review_comments,
        "total_issue_comments": total_issue_comments,
        "total_reviews": total_reviews,
        "total_change_requests": total_change_requests,
        "avg_review_comments_per_pr": avg_review_comments,
        "avg_reviews_per_pr": avg_reviews,
        "change_request_rate": change_request_rate,
    }
    if reviewer_map is not None:
        result["by_reviewer"] = reviewer_map
    return result


def write_output(rows, aggregates, outpath, print_rows=False):
    payload = (
        {"rows": rows if print_rows else [], "aggregates": aggregates}
        if print_rows
        else {"aggregates": aggregates}
    )

    if outpath is None:
        print(json.dumps(payload, indent=2, default=str, ensure_ascii=False))
        return

    # Write JSON to file
    with open(outpath, "w") as f:
        json.dump(payload, f, indent=2, default=str, ensure_ascii=False)
    print(f"Wrote output to {outpath}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--author", required=True, help="GitHub username who opened PRs"
    )
    parser.add_argument("--owner", help="Organization or owner to scope search")
    parser.add_argument(
        "--repo", help="Repository name to scope search (requires --owner)"
    )
    parser.add_argument(
        "--label",
        action="append",
        help="Filter PRs by label (repeatable), e.g. --label bug --label urgent",
    )
    parser.add_argument("--output", help="Output path (json). Omit to print to stdout")
    parser.add_argument(
        "--print-rows", action="store_true", help="Also print per-PR rows to stdout"
    )
    parser.add_argument(
        "--exclude-author-comments",
        action="store_true",
        help="Exclude comments/reviews made by the PR author from counts",
    )
    parser.add_argument(
        "--aggregate-by-reviewer",
        action="store_true",
        help="Also compute aggregates broken down by reviewer",
    )
    args = parser.parse_args()

    outpath = args.output
    token = get_token()
    print(f"Searching PRs by {args.author}...", file=sys.stderr)
    pr_api_paths = list_prs_by_author(
        args.author, token, owner=args.owner, repo=args.repo, labels=args.label
    )
    print(
        f"Found {len(pr_api_paths)} PRs; fetching details (this may take a while)...",
        file=sys.stderr,
    )
    rows, reviewer_map = compute_metrics(
        pr_api_paths,
        token,
        exclude_author_comments=args.exclude_author_comments,
        aggregate_by_reviewer=args.aggregate_by_reviewer,
    )
    ag = aggregate(rows, reviewer_map if args.aggregate_by_reviewer else None)

    # Output format is JSON only

    # Delegate output to write_output (which will include rows only when requested)
    write_output(rows, ag, outpath, print_rows=args.print_rows)


if __name__ == "__main__":
    main()
