"""Minimal REST clients for Jira, Bitbucket and Confluence Data Center (stdlib only).

Auth uses personal access tokens as Bearer tokens:
JIRA_TOKEN, BITBUCKET_TOKEN, CONFLUENCE_TOKEN. Base URLs come from adlc.yaml
or JIRA_URL, BITBUCKET_URL, CONFLUENCE_URL.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from typing import Any


class Rest:
    def __init__(self, base_url: str, token_env: str):
        if not base_url:
            raise SystemExit(f"No base URL configured for {token_env.split('_')[0].title()}.")
        self.base = base_url.rstrip("/")
        token = os.environ.get(token_env)
        if not token:
            raise SystemExit(f"Environment variable {token_env} is not set.")
        self.headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    def request(self, method: str, path: str, params: dict | None = None, body: Any = None) -> Any:
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = None
        headers = dict(self.headers)
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None

    def get(self, path: str, **params: Any) -> Any:
        return self.request("GET", path, params or None)


class Jira(Rest):
    def __init__(self, cfg):
        super().__init__(cfg.jira.get("base_url") or os.environ.get("JIRA_URL", ""), "JIRA_TOKEN")
        self.fields = cfg.jira_fields
        self.project = cfg.jira.get("project")

    def issue(self, key: str) -> dict:
        return self.get(f"/rest/api/2/issue/{key}")

    def search(self, jql: str, fields: list[str], limit: int = 200, expand: str | None = None) -> list[dict]:
        out, start = [], 0
        while True:
            params = {"jql": jql, "fields": ",".join(fields), "startAt": start,
                      "maxResults": min(100, limit - len(out))}
            if expand:
                params["expand"] = expand
            page = self.get("/rest/api/2/search", **params)
            out += page.get("issues", [])
            start += len(page.get("issues", []))
            if start >= page.get("total", 0) or len(out) >= limit or not page.get("issues"):
                return out

    def set_original_estimate(self, key: str, original: str, extra_fields: dict | None = None) -> None:
        """Write Jira's time-tracking original estimate (e.g. '4h 30m') and optional fields."""
        fields = {"timetracking": {"originalEstimate": original}, **(extra_fields or {})}
        self.request("PUT", f"/rest/api/2/issue/{key}", body={"fields": fields})

    def in_progress_with_areas(self) -> dict[str, dict]:
        """Open tickets (To Do and In Progress) with their declared code areas."""
        from .dor import code_areas, text_of

        fid = self.fields.get("code_areas", "code_areas")
        jql = 'statusCategory != Done AND "%s" is not EMPTY' % fid if not fid.startswith("customfield_") \
            else f"statusCategory != Done AND cf[{fid.split('_')[1]}] is not EMPTY"
        if self.project:
            jql = f"project = {self.project} AND " + jql
        out = {}
        for issue in self.search(jql, ["summary", "status", "assignee", fid]):
            f = issue["fields"]
            out[issue["key"]] = {
                "areas": code_areas(issue, self.fields),
                "owner": text_of(f.get("assignee")),
                "status": text_of(f.get("status")),
                "summary": f.get("summary", ""),
            }
        return out


class Bitbucket(Rest):
    def __init__(self, cfg):
        super().__init__(cfg.bitbucket.get("base_url") or os.environ.get("BITBUCKET_URL", ""), "BITBUCKET_TOKEN")
        self.project = cfg.bitbucket.get("project") or os.environ.get("BITBUCKET_PROJECT")
        self.repo = cfg.bitbucket.get("repo") or os.environ.get("BITBUCKET_REPO")
        self.prefix = f"/rest/api/1.0/projects/{self.project}/repos/{self.repo}"

    def open_prs(self, target: str | None = None) -> list[dict]:
        params = {"state": "OPEN", "limit": 100}
        if target:
            params["at"] = f"refs/heads/{target}"
        return self.get(f"{self.prefix}/pull-requests", **params).get("values", [])

    def pr(self, pr_id: int) -> dict:
        return self.get(f"{self.prefix}/pull-requests/{pr_id}")

    def pr_files(self, pr_id: int) -> list[str]:
        vals = self.get(f"{self.prefix}/pull-requests/{pr_id}/changes", limit=1000).get("values", [])
        return [v["path"]["toString"] for v in vals]

    def approvers(self, pr: dict) -> list[str]:
        return [r["user"]["name"] for r in pr.get("reviewers", []) if r.get("approved")]

    def author(self, pr: dict) -> str:
        return pr.get("author", {}).get("user", {}).get("name", "")

    def put_insights_annotations(self, commit: str, key: str, annotations: list[dict]) -> None:
        self.request("POST", f"/rest/insights/1.0/projects/{self.project}/repos/{self.repo}"
                             f"/commits/{commit}/reports/{key}/annotations",
                     body={"annotations": annotations})

    def put_insights_report(self, commit: str, key: str, report: dict) -> None:
        self.request("PUT", f"/rest/insights/1.0/projects/{self.project}/repos/{self.repo}"
                            f"/commits/{commit}/reports/{key}", body=report)

    def merge(self, pr_id: int, version: int) -> dict:
        return self.request("POST", f"{self.prefix}/pull-requests/{pr_id}/merge", {"version": version})


class Confluence(Rest):
    def __init__(self, cfg):
        base = cfg.confluence.get("base_url") or os.environ.get("CONFLUENCE_URL", "")
        super().__init__(base, "CONFLUENCE_TOKEN")

    def page_storage(self, page_id: str) -> str:
        return self.get(f"/rest/api/content/{page_id}", expand="body.storage")["body"]["storage"]["value"]
