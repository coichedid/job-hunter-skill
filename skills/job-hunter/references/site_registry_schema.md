# Site Registry Schema

File: `data/site_registry.json`

Central index of all job sites the skill knows about. Each site entry tracks
its exploration and validation state. The skill reads this file at the start
of Behavior 3 to know which sites to search.

## JSON structure

```json
{
  "sites": [
    {
      "id": "string — unique slug, e.g. 'linkedin', 'gupy', 'catho'",
      "name": "string — display name, e.g. 'LinkedIn Jobs'",
      "base_url": "string — home or jobs URL",
      "status": "string — one of: unexplored | exploring | draft | validated | degraded",
      "last_explored": "string | null — ISO 8601 date of last Behavior 1 run",
      "last_validated": "string | null — ISO 8601 date of last successful Behavior 2",
      "last_searched": "string | null — ISO 8601 date of last Behavior 3 run against this site",
      "degraded_since": "string | null — ISO 8601 date when degradation was first detected",
      "degradation_reason": "string | null — human-readable explanation, e.g. 'zero results across all search terms' or 'CAPTCHA wall encountered'",
      "site_map_file": "string | null — relative path, e.g. 'data/site_maps/linkedin.json'",
      "notes": "string | null — any free-text notes (e.g. 'requires login for full description')"
    }
  ]
}
```

## Status lifecycle

```
unexplored → exploring → draft → validated
                                    ↓
                                degraded → exploring (re-exploration)
```

| Status | Meaning |
|--------|---------|
| `unexplored` | Site registered but Behavior 1 has not run yet |
| `exploring` | Behavior 1 is currently running |
| `draft` | Behavior 1 complete, site_map generated, Behavior 2 not yet run |
| `validated` | Behavior 2 passed with user approval — ready for Behavior 3 |
| `degraded` | Site_map exists but produced zero results in Behavior 3 |

Only sites with `status: "validated"` are used in Behavior 3.

## Initialization

If `data/site_registry.json` does not exist, create it with an empty `sites`
array when a new site is first added.

## Example

```json
{
  "sites": [
    {
      "id": "linkedin",
      "name": "LinkedIn Jobs",
      "base_url": "https://www.linkedin.com/jobs/",
      "status": "validated",
      "last_explored": "2026-03-18",
      "last_validated": "2026-03-18",
      "last_searched": "2026-03-18",
      "degraded_since": null,
      "degradation_reason": null,
      "site_map_file": "data/site_maps/linkedin.json",
      "notes": "Login required to view applicant count. Full description visible without login."
    },
    {
      "id": "gupy",
      "name": "Gupy",
      "base_url": "https://portal.gupy.io/",
      "status": "unexplored",
      "last_explored": null,
      "last_validated": null,
      "last_searched": null,
      "degraded_since": null,
      "degradation_reason": null,
      "site_map_file": null,
      "notes": null
    }
  ]
}
```
