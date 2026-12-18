#!/usr/bin/env python3
"""
scripts/submit_upstream_prs.py
Automates forking, branching, committing, and opening Pull Requests
towards Sakura Ryoko's repositories for Masa mod Spanish translations.
Only shows the plan unless --submit is given.
"""

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from setup_workspace import RAW_BASE_URL, fetch_file_content, resolve_default_branch
from validate_translations import validate_mod

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

UPSTREAM_ORG = "sakura-ryoko"
CENTRAL_REPO_URL = "https://github.com/Aosiika/masa-mods-spanish-translation"
MODS = ["malilib", "litematica", "tweakeroo", "minihud", "itemscroller"]

PR_TITLE = "Update Spanish (es_es) localization"
PR_SUMMARY = """Updates the Spanish (`es_es.json`) localization to match the current `en_us.json` of `{target}` ({keys} keys).

- **Natural wording**: rewritten with the vocabulary of the Spanish-speaking Minecraft community, \
and checked against the official `es_es` strings of the game for block, item and menu names.
- **Accuracy**: descriptions follow the current English text.
- **Validation**: same keys as `en_us.json`, with all placeholders and `\u00a7` formatting codes preserved.

Maintained in: {repo}"""


def build_pr_body(mod: str, target: str) -> str:
    """
    Fills in the upstream Pull Request template with the summary of the translation.
    The rest of the template (such as the AI disclosure) is left for the author to complete.
    """
    keys = len(json.loads(lang_file(mod, "es_es.json").read_text(encoding="utf-8")))
    summary = PR_SUMMARY.format(target=target, keys=keys, repo=CENTRAL_REPO_URL)

    url = f"{RAW_BASE_URL}/{UPSTREAM_ORG}/{mod}/{target}/.github/pull_request_template.md"
    template, status = fetch_file_content(url)
    if status == 404:
        return summary
    if template is None:
        raise RuntimeError(f"Could not download the Pull Request template of {mod} (HTTP {status})")

    body = template.decode("utf-8-sig").replace("\r\n", "\n")
    for old, new in (
        ("<!-- Provide a concise summary of the changes introduced by this PR. -->", summary),
        ("- Closes #[ISSUE_NUMBER]", "None"),
        ("- [ ] Translation / Assets", "- [x] Translation / Assets"),
    ):
        if old not in body:
            raise RuntimeError(f"The Pull Request template of {mod} has changed, not found: {old}")
        body = body.replace(old, new, 1)
    return body


def lang_file(mod: str, name: str) -> Path:
    """Path of a lang file in this workspace."""
    root = Path(__file__).resolve().parent.parent
    return root / f"mods/{mod}/src/main/resources/assets/{mod}/lang/{name}"


def translation_branch(target: str) -> str:
    """A branch per upstream version, so that already merged branches are not reused."""
    return f"translation/es_es-{target.replace('/', '-')}"


def get_github_token() -> str:
    """Retrieves GitHub token from git credential manager."""
    proc = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n",
        capture_output=True,
        text=True,
        check=True,
    )
    token = None
    for line in proc.stdout.splitlines():
        if line.startswith("password="):
            token = line.split("=", 1)[1]
            break
    if not token:
        raise RuntimeError("No GitHub token found in git credential manager.")
    return token


def github_request(
    endpoint: str,
    token: str,
    method: str = "GET",
    data: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Any]:
    """Makes an authenticated GitHub REST API request."""
    url = f"https://api.github.com{endpoint}" if endpoint.startswith("/") else endpoint
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "MasaModsTranslationSync/1.0",
    }
    req_data = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read().decode("utf-8")
            return resp.status, json.loads(content) if content else {}
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"raw": body}
        return err.code, parsed


def get_authenticated_user(token: str) -> str:
    status, data = github_request("/user", token)
    if status != 200:
        raise RuntimeError(f"Failed to authenticate with GitHub: {data}")
    return data["login"]


def ensure_fork(mod: str, token: str, username: str) -> None:
    """Ensures a fork of sakura-ryoko/<mod> exists under username."""
    status, _ = github_request(f"/repos/{username}/{mod}", token)
    if status == 200:
        print(f"  [+] Fork {username}/{mod} already exists.")
        return

    print(f"  [*] Creating fork {username}/{mod} from {UPSTREAM_ORG}/{mod}...")
    status, resp = github_request(
        f"/repos/{UPSTREAM_ORG}/{mod}/forks",
        token,
        method="POST",
        data={"default_branch_only": False},
    )
    if status not in (200, 202):
        raise RuntimeError(f"Failed to create fork for {mod}: {resp}")

    # Poll until fork is ready
    for _ in range(20):
        time.sleep(2)
        s, _ = github_request(f"/repos/{username}/{mod}", token)
        if s == 200:
            print(f"  [+] Fork {username}/{mod} is ready.")
            return
    raise TimeoutError(f"Fork {username}/{mod} took too long to become available.")


def ensure_branch(mod: str, token: str, username: str, target: str) -> str:
    """Ensures translation branch exists on fork based on target branch. Returns branch commit sha."""
    branch = translation_branch(target)

    # 1. Get SHA of the target branch upstream (the one in the fork may be outdated)
    status, data = github_request(f"/repos/{UPSTREAM_ORG}/{mod}/git/ref/heads/{target}", token)
    if status != 200:
        raise RuntimeError(f"Could not find {target} on {UPSTREAM_ORG}/{mod}: {data}")

    base_sha = data["object"]["sha"]

    # 2. Check if translation branch already exists
    status, data = github_request(f"/repos/{username}/{mod}/git/ref/heads/{branch}", token)
    if status == 200:
        print(f"  [+] Branch {branch} exists on {username}/{mod}.")
        return data["object"]["sha"]

    # 3. Create translation branch
    print(f"  [*] Creating branch {branch} at {base_sha[:8]}...")
    status, data = github_request(
        f"/repos/{username}/{mod}/git/refs",
        token,
        method="POST",
        data={
            "ref": f"refs/heads/{branch}",
            "sha": base_sha,
        },
    )
    if status not in (200, 201):
        raise RuntimeError(f"Failed to create branch {branch}: {data}")

    return base_sha


def commit_translation_file(mod: str, token: str, username: str, branch: str) -> None:
    """Commits local es_es.json to translation branch in fork."""
    local_file = lang_file(mod, "es_es.json")
    if not local_file.exists():
        raise FileNotFoundError(f"Local translation file not found: {local_file}")

    file_bytes = local_file.read_bytes()
    encoded_content = base64.b64encode(file_bytes).decode("ascii")

    remote_path = f"src/main/resources/assets/{mod}/lang/es_es.json"
    url_endpoint = f"/repos/{username}/{mod}/contents/{remote_path}?ref={branch}"

    # Check if file already exists in branch to obtain sha
    status, data = github_request(url_endpoint, token)
    file_sha = data.get("sha") if status == 200 else None

    # Check if content is already identical
    if status == 200 and data.get("content"):
        remote_normalized = data["content"].replace("\n", "").replace("\r", "")
        if remote_normalized == encoded_content:
            print(f"  [+] {remote_path} is already up to date in {branch}.")
            return

    commit_payload: Dict[str, Any] = {
        "message": f"Update Spanish (es_es) localization for {mod}",
        "content": encoded_content,
        "branch": branch,
    }
    if file_sha:
        commit_payload["sha"] = file_sha

    print(f"  [*] Committing updated {remote_path} to {username}/{mod}:{branch}...")
    status, resp = github_request(
        f"/repos/{username}/{mod}/contents/{remote_path}",
        token,
        method="PUT",
        data=commit_payload,
    )
    if status not in (200, 201):
        raise RuntimeError(f"Failed to commit file to {branch}: {resp}")
    print(f"  [+] Commit successful: {resp['commit']['sha'][:8]}")


def create_pull_request(mod: str, token: str, username: str, target: str, draft: bool) -> str:
    """Creates Pull Request against sakura-ryoko/<mod>."""
    branch = translation_branch(target)

    # 1. Check if PR already exists
    status, prs = github_request(
        f"/repos/{UPSTREAM_ORG}/{mod}/pulls?head={username}:{branch}&state=open",
        token,
    )
    if status == 200 and prs:
        pr_url = prs[0]["html_url"]
        print(f"  [+] PR already open: {pr_url}")
        return pr_url

    print(f"  [*] Opening Pull Request to {UPSTREAM_ORG}/{mod}:{target}...")
    status, resp = github_request(
        f"/repos/{UPSTREAM_ORG}/{mod}/pulls",
        token,
        method="POST",
        data={
            "title": PR_TITLE,
            "head": f"{username}:{branch}",
            "base": target,
            "body": build_pr_body(mod, target),
            "draft": draft,
            "maintainer_can_modify": True,
        },
    )
    if status not in (200, 201):
        raise RuntimeError(f"Failed to create PR for {mod}: {resp}")

    pr_url = resp["html_url"]
    print(f"  [SUCCESS] Pull Request created: {pr_url}")
    return pr_url


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Open Pull Requests with the local Spanish translations on Sakura Ryoko's repositories."
    )
    parser.add_argument("--mods", default="", help=f"Comma-separated list of mods (defaults to: {', '.join(MODS)})")
    parser.add_argument("--branch", default=None, help="Explicit upstream branch (defaults to the one active in each mod)")
    parser.add_argument("--submit", action="store_true", help="Really push and open the PRs; without it, only show the plan")
    parser.add_argument("--draft", action="store_true", help="With --submit, open the PRs as drafts")
    args = parser.parse_args()

    mods = [m.strip() for m in args.mods.split(",") if m.strip()] or MODS
    unknown = [m for m in mods if m not in MODS]
    if unknown:
        print(f"Error: Unknown mod(s) requested: {', '.join(unknown)}")
        return 1

    failed = [m for m in mods if validate_mod(Path(__file__).resolve().parent.parent, m).has_fatal_errors]
    if failed:
        print(f"Error: validation failed for {', '.join(failed)}. Run scripts/validate_translations.py")
        return 1

    token = username = ""
    if args.submit:
        token = get_github_token()
        username = get_authenticated_user(token)
        print(f"Authenticated as: {username}")

    results: Dict[str, str] = {}
    for mod in mods:
        print(f">>> {mod}")
        try:
            target = resolve_default_branch(mod, args.branch)
            branch = translation_branch(target)
            if not args.submit:
                results[mod] = f"would open a PR: {branch} -> {UPSTREAM_ORG}/{mod}:{target}"
                continue
            ensure_fork(mod, token, username)
            ensure_branch(mod, token, username, target)
            commit_translation_file(mod, token, username, branch)
            results[mod] = create_pull_request(mod, token, username, target, args.draft)
        except Exception as err:
            print(f"  [ERROR] {err}")
            results[mod] = f"ERROR - {err}"

    print("=== Summary ===")
    for mod, result in results.items():
        print(f"  {mod:14}: {result}")
    if not args.submit:
        print("Nothing was sent. Run again with --submit to open the Pull Requests.")
    return 1 if any(r.startswith("ERROR") for r in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
