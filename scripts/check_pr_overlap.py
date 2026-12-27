"""Advisory same-path warnings across open PRs; no repository writes."""
import json
import os
import re
import urllib.request

QUERY = """
query ($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) { number files(first: 100) {
      nodes { path } pageInfo { hasNextPage }
    }}
    pullRequests(states: OPEN, first: 100) {
      nodes { number isDraft files(first: 100) {
        nodes { path } pageInfo { hasNextPage }
      }}
      pageInfo { hasNextPage }
    }
  }
}
"""


def paths(node):
    files = node.get("files")
    if not isinstance(files, dict):
        return set(), True
    nodes = files.get("nodes") or []
    result = {x["path"] for x in nodes if isinstance(x, dict) and isinstance(x.get("path"), str)}
    partial = files.get("pageInfo", {}).get("hasNextPage", True)
    return result, bool(partial)


def analyze(repository):
    current = repository["pullRequest"]
    current_paths, partial = paths(current)
    others = repository["pullRequests"]
    partial |= bool(others.get("pageInfo", {}).get("hasNextPage", True))
    overlaps = []
    for item in others.get("nodes") or []:
        if not item or item.get("number") == current["number"]:
            continue
        other_paths, truncated = paths(item)
        partial |= truncated
        common = sorted(current_paths & other_paths)
        if common:
            overlaps.append((int(item["number"]), common))
    return sorted(overlaps), partial


def safe_path(path):
    return re.sub(r"[^A-Za-z0-9._/ -]", "?", path)[:160]


def main():
    # Do not fetch anything unless actually in the expected PR job.
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        return
    try:
        owner, name = os.environ["GITHUB_REPOSITORY"].split("/", 1)
        number = int(os.environ["PR_NUMBER"])
        token = os.environ["GH_TOKEN"]
        raw = json.dumps({"query": QUERY, "variables": {
            "owner": owner, "name": name, "number": number
        }}).encode("utf-8")
        request = urllib.request.Request(
            "https://api.github.com/graphql", data=raw, method="POST",
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                     "User-Agent": "KS-PR-overlap-advisory"}
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.load(response)
        if data.get("errors"):
            raise ValueError("API returned errors")
        overlaps, partial = analyze(data["data"]["repository"])
    except Exception:
        # Do not reveal HTTP bodies or credentials; primary required tests still run.
        print("::warning::Open PR overlap check unavailable; review overlapping files manually.")
        return
    for number, files in overlaps:
        shown = ", ".join(safe_path(p) for p in files[:10])
        print(f"::warning::PR #{number} overlaps {len(files)} path(s): {shown}. Coordinate before merge.")
    if partial:
        print("::warning::Overlap check is partial (pagination or unavailable file list).")
    elif not overlaps:
        print("No overlapping paths found in the complete returned open PR set.")
    print(f"Open PR overlap warnings: {len(overlaps)}; advisory only, main protection still applies.")


if __name__ == "__main__":
    main()
