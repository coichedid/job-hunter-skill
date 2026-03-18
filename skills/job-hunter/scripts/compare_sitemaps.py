#!/usr/bin/env python3
"""
compare_sitemaps.py — Diff two site_map versions and produce a human-readable
change summary.

Called by Behavior 1 when re-exploring a site that already has a validated
site_map. Helps the agent detect selector drift, new/removed filters, and
pagination changes before replacing the old map.

Usage:
  python compare_sitemaps.py --old data/site_maps/gupy.json \
                             --new /tmp/gupy_new.json

Output:
  Prints a Markdown summary of changes to stdout.
  Exit code 0 = identical or only minor changes (metadata/dates).
  Exit code 1 = structural changes detected (selectors, filters, pagination).
  Exit code 2 = file error.
"""

import argparse
import json
import sys
from pathlib import Path


# ── Fields compared ────────────────────────────────────────────────────────────
# These are the fields that matter for agent navigation. Metadata (dates, status,
# version) is intentionally excluded from structural comparison.

STRUCTURAL_FIELDS = [
    "search.entry_url",
    "search.input.selector",
    "search.input.selector_type",
    "search.input.submit.type",
    "search.input.submit.selector",
    "results.container_selector",
    "results.item_selector",
    "results.fields.title.selector",
    "results.fields.title.attribute",
    "results.fields.company.selector",
    "results.fields.location.selector",
    "results.fields.job_url.selector",
    "results.fields.job_url.attribute",
    "results.empty_state_selector",
    "pagination.type",
    "pagination.selector",
    "pagination.max_pages",
    "job_detail.description_selector",
    "job_detail.title_selector",
    "job_detail.login_required",
]

FILTER_KEYS = ["name", "available", "type", "selector", "url_param"]


# ── Helpers ────────────────────────────────────────────────────────────────────

def _get_nested(obj: dict, dotpath: str):
    """Get a value from a nested dict using dot notation."""
    keys = dotpath.split(".")
    cur = obj
    for k in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _load(path: Path) -> dict:
    if not path.exists():
        print(f"ERROR: File not found: {path}", file=sys.stderr)
        sys.exit(2)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {path}: {exc}", file=sys.stderr)
        sys.exit(2)


def _fmt(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    return repr(str(value))


# ── Comparison logic ──────────────────────────────────────────────────────────

def compare(old: dict, new: dict) -> tuple[list[str], bool]:
    """
    Compare two site_map dicts.

    Returns (change_lines, has_structural_changes).
    change_lines is a list of Markdown strings describing each change.
    has_structural_changes is True if any structural field changed.
    """
    changes = []
    structural_changed = False

    # ── Structural fields ──────────────────────────────────────────────────────
    for field in STRUCTURAL_FIELDS:
        old_val = _get_nested(old, field)
        new_val = _get_nested(new, field)
        if old_val != new_val:
            changes.append(
                f"- **{field}**: {_fmt(old_val)} → {_fmt(new_val)}"
            )
            structural_changed = True

    # ── Filters ───────────────────────────────────────────────────────────────
    old_filters = {f.get("name"): f for f in old.get("filters", [])}
    new_filters = {f.get("name"): f for f in new.get("filters", [])}

    added_filters = set(new_filters) - set(old_filters)
    removed_filters = set(old_filters) - set(new_filters)

    for name in sorted(added_filters):
        changes.append(f"- **filter added**: `{name}`")
        structural_changed = True

    for name in sorted(removed_filters):
        changes.append(f"- **filter removed**: `{name}`")
        structural_changed = True

    for name in set(old_filters) & set(new_filters):
        for key in FILTER_KEYS:
            ov = old_filters[name].get(key)
            nv = new_filters[name].get(key)
            if ov != nv:
                changes.append(
                    f"- **filter `{name}`.{key}**: {_fmt(ov)} → {_fmt(nv)}"
                )
                structural_changed = True

    # ── Limitations ───────────────────────────────────────────────────────────
    old_lims = set(old.get("limitations", []))
    new_lims = set(new.get("limitations", []))
    for lim in sorted(new_lims - old_lims):
        changes.append(f"- **limitation added**: {lim!r}")
    for lim in sorted(old_lims - new_lims):
        changes.append(f"- **limitation removed**: {lim!r}")

    return changes, structural_changed


# ── Reporting ──────────────────────────────────────────────────────────────────

def build_report(old: dict, new: dict, changes: list[str], structural: bool) -> str:
    old_v = old.get("version", 1)
    new_v = new.get("version", old_v + 1)
    site = old.get("site_name") or old.get("site_id") or "unknown"

    lines = [
        f"## Site_map diff — {site}",
        f"Version {old_v} → {new_v}",
        "",
    ]

    if not changes:
        lines.append("✅ No structural changes detected. Selectors and navigation logic are identical.")
        lines.append("Only metadata (dates, status, version) differs.")
    else:
        severity = "⚠️ **Structural changes detected**" if structural else "ℹ️ Minor changes"
        lines.append(f"{severity} ({len(changes)} field(s) changed):")
        lines.append("")
        lines.extend(changes)
        lines.append("")
        if structural:
            lines.append(
                "> **Action required:** Review the changes above before replacing the validated "
                "site_map. Run Behavior 2 (Quality Proof) after replacing to re-validate."
            )
        else:
            lines.append("> No action required — changes are cosmetic or additive only.")

    return "\n".join(lines)


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Diff two site_map JSON files and report structural changes."
    )
    parser.add_argument("--old", required=True, metavar="FILE",
                        help="Path to the existing (current) site_map JSON")
    parser.add_argument("--new", required=True, metavar="FILE",
                        help="Path to the newly generated site_map JSON")
    parser.add_argument("--quiet", action="store_true",
                        help="Suppress report output; only set exit code")
    args = parser.parse_args()

    old = _load(Path(args.old))
    new = _load(Path(args.new))

    changes, structural = compare(old, new)
    report = build_report(old, new, changes, structural)

    if not args.quiet:
        print(report)

    sys.exit(1 if structural else 0)


if __name__ == "__main__":
    main()
