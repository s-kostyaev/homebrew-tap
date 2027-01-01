#!/usr/bin/env python3
"""Synchronize and verify Homebrew formulas against upstream GitHub Releases.

Pure stdlib implementation (no third-party dependencies).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

HOMEPAGE_RE = re.compile(
    r'^\s*homepage\s+"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)"\s*$'
)
VERSION_RE = re.compile(r'^(\s*version\s+")([^"]+)("\s*)$')
SAFE_VERSION_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)*(?:-[0-9A-Za-z.-]+)?$")
URL_RE = re.compile(
    r'^\s*url\s+"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/releases/download/v#\{version\}/([^"]+)"\s*$'
)
SHA256_RE = re.compile(r'^(\s*sha256\s+")([0-9a-f]{64})("\s*)$')
DIGEST_RE = re.compile(r"^sha256:([0-9a-f]{64})$")
SIDECAR_LINE_RE = re.compile(r"^([0-9a-fA-F]{64})(?:\s+\*?(.+))?$")

ALLOWED_DOWNLOAD_HOSTS = frozenset(
    {
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    }
)
MAX_SIDECAR_BYTES = 4096
HTTP_TIMEOUT_SECONDS = 30


class FormulaParseError(ValueError):
    """Raised when a Homebrew formula does not match expected structure."""


class ReleaseIntegrityError(RuntimeError):
    """Raised when upstream release metadata or checksums fail validation."""


@dataclass(frozen=True)
class AssetSpec:
    url_line_idx: int
    sha_line_idx: int
    asset_template: str
    current_sha256: str


@dataclass(frozen=True)
class ParsedFormula:
    name: str
    path: Path
    owner: str
    repo: str
    version_line_idx: int
    current_version: str
    assets: tuple[AssetSpec, ...]
    lines: tuple[str, ...]
    trailing_newline: bool


@dataclass(frozen=True)
class AssetCheck:
    asset_name: str
    current_sha256: str
    expected_sha256: str | None
    sha_line_idx: int
    sidecar_verified: bool


@dataclass(frozen=True)
class FormulaResult:
    name: str
    repo: str
    current_version: str
    latest_version: str | None
    status: str  # ok | updated | drift | in_progress | incomplete_release | error
    details: str
    changed: bool = False
    asset_checks: tuple[AssetCheck, ...] = ()


class _SafeGitHubRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Allow HTTPS redirects only to GitHub-owned asset hosts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_DOWNLOAD_HOSTS:
            raise ReleaseIntegrityError(
                f"Refused redirect to untrusted host: {parsed.scheme}://{parsed.hostname}"
            )
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None:
            # Strip GitHub API auth header when redirected to asset storage hosts.
            if parsed.hostname != "github.com":
                new_req.remove_header("Authorization")
        return new_req


def resolve_github_token() -> str | None:
    for env_var in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(env_var, "").strip()
        if value:
            return value
    if shutil.which("gh"):
        try:
            proc = subprocess.run(
                ["gh", "auth", "token"],
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def parse_formula_text(path: Path, text: str) -> ParsedFormula:
    trailing_newline = text.endswith("\n")
    lines = text.splitlines()
    owner: str | None = None
    repo: str | None = None
    version_line_idx: int | None = None
    current_version: str | None = None
    assets: list[AssetSpec] = []

    pending_url: tuple[int, str, str, str] | None = None

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if pending_url is not None:
            if not stripped or stripped.startswith("#"):
                continue
            sha_match = SHA256_RE.match(line)
            if not sha_match:
                raise FormulaParseError(
                    f"{path}: line {idx + 1}: expected sha256 immediately after url on line {pending_url[0] + 1}"
                )
            url_idx, url_owner, url_repo, asset_template = pending_url
            assets.append(
                AssetSpec(
                    url_line_idx=url_idx,
                    sha_line_idx=idx,
                    asset_template=asset_template,
                    current_sha256=sha_match.group(2),
                )
            )
            if owner is not None and (url_owner != owner or url_repo != repo):
                raise FormulaParseError(
                    f"{path}: line {url_idx + 1}: url repo {url_owner}/{url_repo} does not match homepage {owner}/{repo}"
                )
            pending_url = None
            continue

        hp_match = HOMEPAGE_RE.match(line)
        if hp_match:
            if owner is not None:
                raise FormulaParseError(f"{path}: duplicate homepage declaration")
            owner, repo = hp_match.group(1), hp_match.group(2)
            continue

        ver_match = VERSION_RE.match(line)
        if ver_match:
            if version_line_idx is not None:
                raise FormulaParseError(f"{path}: duplicate version declaration")
            version_line_idx = idx
            current_version = ver_match.group(2)
            continue

        url_match = URL_RE.match(line)
        if url_match:
            pending_url = (idx, url_match.group(1), url_match.group(2), url_match.group(3))
            continue

        if SHA256_RE.match(line):
            raise FormulaParseError(
                f"{path}: line {idx + 1}: sha256 without a preceding GitHub release url"
            )

    if pending_url is not None:
        raise FormulaParseError(
            f"{path}: line {pending_url[0] + 1}: url has no matching sha256"
        )
    if owner is None or repo is None:
        raise FormulaParseError(f"{path}: missing GitHub homepage declaration")
    if version_line_idx is None or current_version is None:
        raise FormulaParseError(f"{path}: missing version declaration")
    if not assets:
        raise FormulaParseError(f"{path}: no GitHub release url/sha256 pairs found")

    # Re-validate repo match in case url appeared before homepage.
    for asset in assets:
        url_match = URL_RE.match(lines[asset.url_line_idx])
        assert url_match is not None
        if url_match.group(1) != owner or url_match.group(2) != repo:
            raise FormulaParseError(
                f"{path}: line {asset.url_line_idx + 1}: url repo {url_match.group(1)}/{url_match.group(2)} "
                f"does not match homepage {owner}/{repo}"
            )

    return ParsedFormula(
        name=path.stem,
        path=path,
        owner=owner,
        repo=repo,
        version_line_idx=version_line_idx,
        current_version=current_version,
        assets=tuple(assets),
        lines=tuple(lines),
        trailing_newline=trailing_newline,
    )


def parse_sidecar_sha256(content: str, expected_asset_name: str) -> str:
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = SIDECAR_LINE_RE.match(line)
        if not match:
            raise ReleaseIntegrityError(
                f"Malformed .sha256 sidecar line for {expected_asset_name}: {line!r}"
            )
        digest = match.group(1).lower()
        listed_name = match.group(2)
        if listed_name is not None:
            listed_base = os.path.basename(listed_name.strip())
            if listed_base != expected_asset_name:
                raise ReleaseIntegrityError(
                    f"Sidecar .sha256 filename mismatch: expected {expected_asset_name!r}, got {listed_base!r}"
                )
        return digest
    raise ReleaseIntegrityError(f"Empty .sha256 sidecar for {expected_asset_name}")


def parse_iso8601_utc(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def fetch_latest_release_http(owner: str, repo: str, token: str | None) -> dict[str, Any]:
    url = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "s-kostyaev-homebrew-tap-sync/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read(512).decode("utf-8", errors="replace")
        raise ReleaseIntegrityError(
            f"GitHub API HTTP {exc.code} for {owner}/{repo}/releases/latest: {body.strip()}"
        ) from exc
    except urllib.error.URLError as exc:
        raise ReleaseIntegrityError(
            f"Network error fetching {owner}/{repo}/releases/latest: {exc.reason}"
        ) from exc


def fetch_sidecar_http(download_url: str, token: str | None) -> str:
    parsed = urllib.parse.urlparse(download_url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_DOWNLOAD_HOSTS:
        raise ReleaseIntegrityError(
            f"Refused sidecar download from untrusted URL: {download_url}"
        )
    headers = {"User-Agent": "s-kostyaev-homebrew-tap-sync/1.0"}
    if token and parsed.hostname == "github.com":
        headers["Authorization"] = f"Bearer {token}"
    opener = urllib.request.build_opener(_SafeGitHubRedirectHandler())
    req = urllib.request.Request(download_url, headers=headers)
    try:
        with opener.open(req, timeout=HTTP_TIMEOUT_SECONDS) as resp:
            data = resp.read(MAX_SIDECAR_BYTES + 1)
            if len(data) > MAX_SIDECAR_BYTES:
                raise ReleaseIntegrityError(
                    f"Sidecar file exceeded {MAX_SIDECAR_BYTES} bytes: {download_url}"
                )
            return data.decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise ReleaseIntegrityError(
            f"HTTP {exc.code} downloading sidecar {download_url}"
        ) from exc
    except urllib.error.URLError as exc:
        raise ReleaseIntegrityError(
            f"Network error downloading sidecar {download_url}: {exc.reason}"
        ) from exc


def render_updated_formula(
    formula: ParsedFormula,
    latest_version: str,
    asset_checks: Sequence[AssetCheck],
) -> str:
    if not SAFE_VERSION_RE.match(latest_version):
        raise ReleaseIntegrityError(f"Unsafe version string: {latest_version!r}")

    lines = list(formula.lines)
    ver_match = VERSION_RE.match(lines[formula.version_line_idx])
    assert ver_match is not None
    lines[formula.version_line_idx] = (
        f"{ver_match.group(1)}{latest_version}{ver_match.group(3)}"
    )

    for check in asset_checks:
        assert check.expected_sha256 is not None
        sha_match = SHA256_RE.match(lines[check.sha_line_idx])
        assert sha_match is not None
        lines[check.sha_line_idx] = (
            f"{sha_match.group(1)}{check.expected_sha256}{sha_match.group(3)}"
        )

    output = "\n".join(lines)
    if formula.trailing_newline:
        output += "\n"
    return output


def atomic_write_text(path: Path, content: str) -> None:
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def evaluate_formula(
    formula: ParsedFormula,
    *,
    write: bool,
    grace_minutes: int,
    now_utc: dt.datetime,
    fetch_release: Callable[[str, str], dict[str, Any]],
    fetch_sidecar: Callable[[str], str],
) -> FormulaResult:
    repo_slug = f"{formula.owner}/{formula.repo}"
    try:
        release = fetch_release(formula.owner, formula.repo)
    except Exception as exc:
        return FormulaResult(
            name=formula.name,
            repo=repo_slug,
            current_version=formula.current_version,
            latest_version=None,
            status="error",
            details=str(exc),
        )

    if release.get("draft") or release.get("prerelease"):
        return FormulaResult(
            name=formula.name,
            repo=repo_slug,
            current_version=formula.current_version,
            latest_version=None,
            status="error",
            details="Latest release is marked draft or prerelease",
        )

    tag_name = str(release.get("tag_name") or "").strip()
    if not tag_name.startswith("v"):
        return FormulaResult(
            name=formula.name,
            repo=repo_slug,
            current_version=formula.current_version,
            latest_version=None,
            status="error",
            details=f"Latest tag {tag_name!r} does not start with 'v'",
        )

    latest_version = tag_name[1:]
    if not SAFE_VERSION_RE.match(latest_version):
        return FormulaResult(
            name=formula.name,
            repo=repo_slug,
            current_version=formula.current_version,
            latest_version=latest_version,
            status="error",
            details=f"Unsafe version format in tag {tag_name!r}",
        )

    assets_by_name: dict[str, dict[str, Any]] = {}
    for item in release.get("assets") or []:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            assets_by_name[item["name"]] = item

    missing_assets: list[str] = []
    checks: list[AssetCheck] = []

    for spec in formula.assets:
        asset_name = spec.asset_template.replace("#{version}", latest_version)
        asset_obj = assets_by_name.get(asset_name)
        if asset_obj is None:
            missing_assets.append(asset_name)
            continue

        api_sha: str | None = None
        raw_digest = asset_obj.get("digest")
        if raw_digest is not None:
            digest_match = DIGEST_RE.match(str(raw_digest).strip())
            if not digest_match:
                return FormulaResult(
                    name=formula.name,
                    repo=repo_slug,
                    current_version=formula.current_version,
                    latest_version=latest_version,
                    status="error",
                    details=f"Unexpected digest format for {asset_name}: {raw_digest!r}",
                )
            api_sha = digest_match.group(1).lower()

        sidecar_sha: str | None = None
        sidecar_obj = assets_by_name.get(f"{asset_name}.sha256")
        if sidecar_obj is not None:
            sidecar_url = str(sidecar_obj.get("browser_download_url") or "")
            try:
                sidecar_text = fetch_sidecar(sidecar_url)
                sidecar_sha = parse_sidecar_sha256(sidecar_text, asset_name)
            except Exception as exc:
                return FormulaResult(
                    name=formula.name,
                    repo=repo_slug,
                    current_version=formula.current_version,
                    latest_version=latest_version,
                    status="error",
                    details=f"Failed verifying {asset_name}.sha256: {exc}",
                )

        if api_sha is not None and sidecar_sha is not None and api_sha != sidecar_sha:
            return FormulaResult(
                name=formula.name,
                repo=repo_slug,
                current_version=formula.current_version,
                latest_version=latest_version,
                status="error",
                details=(
                    f"Checksum conflict for {asset_name}: GitHub API digest "
                    f"{api_sha[:12]} != .sha256 sidecar {sidecar_sha[:12]}"
                ),
            )

        expected_sha = api_sha or sidecar_sha
        if expected_sha is None:
            return FormulaResult(
                name=formula.name,
                repo=repo_slug,
                current_version=formula.current_version,
                latest_version=latest_version,
                status="error",
                details=f"No SHA256 digest or .sha256 sidecar available for {asset_name}",
            )

        checks.append(
            AssetCheck(
                asset_name=asset_name,
                current_sha256=spec.current_sha256,
                expected_sha256=expected_sha,
                sha_line_idx=spec.sha_line_idx,
                sidecar_verified=sidecar_sha is not None,
            )
        )

    if missing_assets:
        published_at = parse_iso8601_utc(release.get("published_at"))
        age_minutes: float | None = None
        if published_at is not None:
            age_minutes = max(0.0, (now_utc - published_at).total_seconds() / 60.0)
        missing_str = ", ".join(missing_assets)
        if write and age_minutes is not None and age_minutes < grace_minutes:
            return FormulaResult(
                name=formula.name,
                repo=repo_slug,
                current_version=formula.current_version,
                latest_version=latest_version,
                status="in_progress",
                details=(
                    f"Release v{latest_version} published {age_minutes:.1f}m ago; "
                    f"waiting for missing asset(s): {missing_str}"
                ),
            )
        return FormulaResult(
            name=formula.name,
            repo=repo_slug,
            current_version=formula.current_version,
            latest_version=latest_version,
            status="incomplete_release",
            details=f"Release v{latest_version} missing asset(s): {missing_str}",
        )

    version_changed = formula.current_version != latest_version
    sha_diffs = [c for c in checks if c.current_sha256 != c.expected_sha256]

    if not version_changed and not sha_diffs:
        return FormulaResult(
            name=formula.name,
            repo=repo_slug,
            current_version=formula.current_version,
            latest_version=latest_version,
            status="ok",
            details="up to date",
            asset_checks=tuple(checks),
        )

    reasons: list[str] = []
    if version_changed:
        reasons.append(f"version {formula.current_version} -> {latest_version}")
    if sha_diffs:
        diff_names = ", ".join(
            f"{c.asset_name} ({c.current_sha256[:12]} -> {c.expected_sha256[:12]})"
            for c in sha_diffs
            if c.expected_sha256 is not None
        )
        reasons.append(f"sha256 mismatch: {diff_names}")
    detail_str = "; ".join(reasons)

    if not write:
        return FormulaResult(
            name=formula.name,
            repo=repo_slug,
            current_version=formula.current_version,
            latest_version=latest_version,
            status="drift",
            details=detail_str,
            asset_checks=tuple(checks),
        )

    updated_text = render_updated_formula(formula, latest_version, checks)
    atomic_write_text(formula.path, updated_text)
    return FormulaResult(
        name=formula.name,
        repo=repo_slug,
        current_version=formula.current_version,
        latest_version=latest_version,
        status="updated",
        details=detail_str,
        changed=True,
        asset_checks=tuple(checks),
    )


def format_table(results: Sequence[FormulaResult]) -> str:
    header = f"{'FORMULA':<12} {'TAP':<10} {'LATEST':<10} {'STATUS':<19} DETAILS"
    rows = [header, "-" * len(header)]
    for res in results:
        latest = res.latest_version or "-"
        rows.append(
            f"{res.name:<12} {res.current_version:<10} {latest:<10} {res.status:<19} {res.details}"
        )
    return "\n".join(rows)


def format_markdown_summary(results: Sequence[FormulaResult]) -> str:
    updated = [r for r in results if r.status == "updated"]
    lines = ["## Formula Updates", ""]
    if not updated:
        lines.append("No formulas changed.")
    else:
        lines.append("| Formula | Repo | Tap Version | Latest Version | Changes |")
        lines.append("| --- | --- | --- | --- | --- |")
        for res in updated:
            lines.append(
                f"| `{res.name}` | `{res.repo}` | `{res.current_version}` | "
                f"`{res.latest_version}` | {res.details} |"
            )
    warnings = [r for r in results if r.status in ("in_progress", "incomplete_release", "error")]
    if warnings:
        lines.extend(["", "### Notes / Warnings", ""])
        for res in warnings:
            lines.append(f"- `{res.name}` ({res.status}): {res.details}")
    return "\n".join(lines) + "\n"


def discover_formulas(formula_dir: Path, selected: Sequence[str] | None) -> list[Path]:
    all_paths = sorted(formula_dir.glob("*.rb"))
    if not selected:
        return all_paths
    wanted = set(selected)
    chosen = [p for p in all_paths if p.stem in wanted]
    missing = sorted(wanted - {p.stem for p in chosen})
    if missing:
        raise FileNotFoundError(f"Unknown formula(s): {', '.join(missing)}")
    return chosen


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check or synchronize Formula/*.rb against upstream GitHub Releases."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="Read-only drift check (default). Exits 1 on any drift or error.",
    )
    mode.add_argument(
        "--write",
        action="store_true",
        help="Update Formula/*.rb in place when upstream releases differ.",
    )
    parser.add_argument(
        "--formula-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "Formula",
        help="Path to Formula directory (default: repo Formula/).",
    )
    parser.add_argument(
        "--formula",
        action="append",
        dest="formulas",
        help="Limit to specific formula name(s); repeatable.",
    )
    parser.add_argument(
        "--grace-minutes",
        type=int,
        default=30,
        help="In --write mode, treat missing assets on releases newer than N minutes as in_progress (default: 30).",
    )
    parser.add_argument(
        "--summary-file",
        type=Path,
        help="Optional path to write a Markdown summary of changes.",
    )
    parser.add_argument(
        "--changed-file",
        type=Path,
        help="Optional path to write changed formula names (one per line).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    args = parser.parse_args(argv)

    write_mode = bool(args.write)
    token = resolve_github_token()
    now_utc = dt.datetime.now(dt.timezone.utc)

    try:
        formula_paths = discover_formulas(args.formula_dir, args.formulas)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not formula_paths:
        print(f"ERROR: no Formula/*.rb files found in {args.formula_dir}", file=sys.stderr)
        return 2

    results: list[FormulaResult] = []
    for path in formula_paths:
        try:
            parsed = parse_formula_text(path, path.read_text(encoding="utf-8"))
        except FormulaParseError as exc:
            results.append(
                FormulaResult(
                    name=path.stem,
                    repo="-",
                    current_version="-",
                    latest_version=None,
                    status="error",
                    details=str(exc),
                )
            )
            continue

        res = evaluate_formula(
            parsed,
            write=write_mode,
            grace_minutes=args.grace_minutes,
            now_utc=now_utc,
            fetch_release=lambda o, r: fetch_latest_release_http(o, r, token),
            fetch_sidecar=lambda u: fetch_sidecar_http(u, token),
        )
        results.append(res)

    if args.summary_file:
        args.summary_file.parent.mkdir(parents=True, exist_ok=True)
        args.summary_file.write_text(format_markdown_summary(results), encoding="utf-8")

    if args.changed_file:
        args.changed_file.parent.mkdir(parents=True, exist_ok=True)
        changed_names = [r.name for r in results if r.changed]
        args.changed_file.write_text(
            ("\n".join(changed_names) + ("\n" if changed_names else "")),
            encoding="utf-8",
        )

    if args.json:
        payload = [
            {
                "name": r.name,
                "repo": r.repo,
                "current_version": r.current_version,
                "latest_version": r.latest_version,
                "status": r.status,
                "changed": r.changed,
                "details": r.details,
            }
            for r in results
        ]
        print(json.dumps(payload, indent=2))
    else:
        print(format_table(results))

    if write_mode:
        has_hard_failure = any(
            r.status in ("error", "incomplete_release") for r in results
        )
        return 1 if has_hard_failure else 0

    has_check_failure = any(r.status != "ok" for r in results)
    return 1 if has_check_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
