#!/usr/bin/env python3
"""
check_degradation.py — Evaluate whether a site_map has become degraded and
update site_registry.json accordingly.

Called by Behavior 3 after each site's search loop completes.

Usage:
  python check_degradation.py \
    --site linkedin \
    --results 0 \
    --reason zero_results \
    --registry data/site_registry.json

  python check_degradation.py \
    --site linkedin \
    --results 23 \
    --registry data/site_registry.json

Exit codes:
  0 — site is healthy (results > 0, no error)
  1 — site is degraded (marked in registry)
  2 — site_id not found in registry
  3 — registry file missing or invalid JSON

Degradation reasons (--reason):
  zero_results    All search terms returned 0 results (default when --results=0)
  captcha         Navigation stopped by a CAPTCHA challenge
  login_wall      Navigation stopped by a mandatory login wall
  selector_error  A key selector from the site_map threw an error or matched nothing
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path


# ── Helpers ───────────────────────────────────────────────────────────────────

VALID_REASONS = {"zero_results", "captcha", "login_wall", "selector_error"}

REASON_MESSAGES = {
    "zero_results":   "zero results across all search terms",
    "captcha":        "CAPTCHA wall encountered during navigation",
    "login_wall":     "mandatory login wall blocked navigation",
    "selector_error": "key selector from site_map failed or matched nothing",
}


def _load_registry(path: Path) -> dict:
    if not path.exists():
        print(f"ERROR: Registry file not found: {path}", file=sys.stderr)
        sys.exit(3)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {path}: {exc}", file=sys.stderr)
        sys.exit(3)


def _save_registry(path: Path, registry: dict) -> None:
    path.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _find_site(registry: dict, site_id: str) -> tuple[int, dict] | None:
    """Return (index, site_entry) or None if not found."""
    for i, site in enumerate(registry.get("sites", [])):
        if site.get("id") == site_id:
            return i, site
    return None


# ── Core logic ────────────────────────────────────────────────────────────────

def evaluate(
    site_id: str,
    results: int,
    reason: str | None,
    registry_path: Path,
    quiet: bool = False,
) -> bool:
    """
    Evaluate degradation and update the registry.

    Returns True if the site is degraded, False if healthy.
    """
    today = date.today().isoformat()
    registry = _load_registry(registry_path)

    match = _find_site(registry, site_id)
    if match is None:
        print(
            f"ERROR: Site '{site_id}' not found in registry ({registry_path})",
            file=sys.stderr,
        )
        sys.exit(2)

    idx, site = match

    # ── Always update last_searched ───────────────────────────────────────────
    site["last_searched"] = today

    # ── Determine whether the site is degraded ────────────────────────────────
    # Explicit reason flag takes precedence; otherwise infer from result count.
    if reason and reason in VALID_REASONS and reason != "zero_results":
        # Explicit non-zero-results failure (captcha, login_wall, selector_error)
        is_degraded = True
        degradation_msg = REASON_MESSAGES[reason]
    elif results == 0:
        is_degraded = True
        degradation_msg = REASON_MESSAGES["zero_results"]
    else:
        is_degraded = False
        degradation_msg = None

    # ── Update registry entry ─────────────────────────────────────────────────
    if is_degraded:
        site["status"] = "degraded"
        # Preserve original degraded_since if the site was already degraded
        if not site.get("degraded_since"):
            site["degraded_since"] = today
        site["degradation_reason"] = degradation_msg
        if not quiet:
            print(
                f"[degraded] {site_id}: {degradation_msg}",
                file=sys.stderr,
            )
    else:
        # Healthy — clear any previous degradation markers
        site["status"] = "validated"
        site["degraded_since"] = None
        site["degradation_reason"] = None
        if not quiet:
            print(
                f"[healthy]  {site_id}: {results} result(s) found, status kept as validated",
                file=sys.stderr,
            )

    registry["sites"][idx] = site
    _save_registry(registry_path, registry)

    return is_degraded


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Check site_map health and update site_registry.json."
    )
    parser.add_argument(
        "--site", required=True, metavar="SITE_ID",
        help="Site identifier as registered in site_registry.json (e.g. 'linkedin')"
    )
    parser.add_argument(
        "--results", required=True, type=int, metavar="N",
        help="Total number of job results collected across all search terms for this site"
    )
    parser.add_argument(
        "--reason", default=None, choices=list(VALID_REASONS),
        help=(
            "Explicit degradation reason. Omit if the only signal is zero results. "
            "Choices: " + ", ".join(VALID_REASONS)
        ),
    )
    parser.add_argument(
        "--registry", default="data/site_registry.json", metavar="FILE",
        help="Path to site_registry.json (default: data/site_registry.json)"
    )
    parser.add_argument(
        "--quiet", action="store_true",
        help="Suppress informational output to stderr"
    )
    args = parser.parse_args()

    registry_path = Path(args.registry)
    degraded = evaluate(
        site_id=args.site,
        results=args.results,
        reason=args.reason,
        registry_path=registry_path,
        quiet=args.quiet,
    )

    sys.exit(1 if degraded else 0)


if __name__ == "__main__":
    main()
