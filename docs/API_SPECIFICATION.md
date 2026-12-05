# PackSmart API Specification

## Conventions

- Base path: `/api/v1`; JSON request and response bodies unless noted.
- UUIDs use canonical string representation. Dimensions are positive decimal values with an explicit unit (`mm`, `cm`, `m`, `in`).
- Phase 3 authentication/project and Phase 4 container/package endpoints are implemented; packing, metrics, and advisor sections remain planned contracts.
- Protected Phase 3 and Phase 4 routes require `Authorization: Bearer <access-token>`. Nested resources are always owner- and project-scoped.
- Project listing currently returns the authenticated user's project array; pagination is deferred.

## Common error response

Implemented HTTP errors use FastAPI's `{"detail": "..."}` form. Validation errors use `{"detail": [{"type": "...", "loc": [...], "msg": "..."}]}`. Raw request values and exception context are omitted. Never return SQL text, connection strings, password hashes, passwords, JWTs in error details, or provider secrets.

## Error and status policy

| Status | Meaning |
| --- | --- |
| `400` | Malformed request or invalid state transition |
| `401` | Missing, expired, or invalid authentication |
| `403` | Authenticated user lacks permission |
| `404` | Resource missing or not visible to this user |
| `409` | Uniqueness or state conflict |
| `422` | Field/schema validation failure |
| `429` | Reserved for a future rate limiter; Phase 3 does not implement throttling |
| `503` | Database, packing worker, or advisor unavailable |
| `500` | Unexpected error with a request ID; no internal details |

## Authentication

### `POST /api/v1/auth/register`

- Implemented; public endpoint.
- Body: `name` string of 1-120 characters, `email` valid email up to 320 characters, and `password` of 12-128 characters.
- Name and email are trimmed; email is normalized to lowercase before lookup and storage.
- Success `201`: `{"user":{"id":"uuid","name":"Asha","email":"asha@example.com","created_at":"ISO-8601"}}`.
- Errors: `409` normalized email already exists; `422` invalid fields. Validation errors do not echo raw submitted values.
- Passwords are stored as Argon2id hashes. Plaintext passwords and hashes are never returned.

### `POST /api/v1/auth/login`

- Implemented; public endpoint.
- Body: `email` valid email up to 320 characters and `password` up to 128 characters. Email normalization matches registration.
- Success `200`: `{"access_token":"<signed-jwt>","token_type":"bearer","expires_in":900,"user":{"id":"uuid","name":"Asha","email":"asha@example.com","created_at":"ISO-8601"}}`.
- The access token uses HS256 and contains `sub` (user UUID), `iat`, and `exp`. Expiration is controlled by the existing `access_token_minutes` setting (15 minutes by default). Decoding explicitly allows HS256 only.
- Errors: `401` uses the same generic message for unknown email and incorrect password; `422` malformed fields; `503` secure token configuration unavailable.

### `GET /api/v1/auth/me`

- Implemented; requires a valid bearer access token and an existing user.
- Success `200`: `{"id":"uuid","name":"Asha","email":"asha@example.com","created_at":"ISO-8601"}`.
- Errors: `401` for missing, malformed, invalid, expired, incomplete-claim, or unknown-user tokens.

No refresh-token endpoint, refresh cookie, OAuth, or social login is implemented in Phase 3.

## Projects

### `GET /api/v1/projects`

- Implemented; requires bearer authentication.
- Returns a JSON array containing only projects owned by the authenticated user.
- Success `200`: `[{"id":"uuid","project_name":"Warehouse A","description":null,"status":"active","created_at":"ISO-8601","updated_at":"ISO-8601"}]`.
- Errors: `401` unauthenticated.

### `POST /api/v1/projects`

- Implemented; requires bearer authentication.
- Body: `project_name` string of 1-160 characters; optional `description` up to 4,000 characters. Unknown fields, including `user_id`, are rejected.
- Success `201`: project resource with UUID, owner-private fields omitted, and timestamps.
- Errors: `401`, `422` invalid fields.

### `GET /api/v1/projects/{project_id}`

- Implemented; requires bearer authentication and a UUID path parameter.
- Returns the project resource only.
- Errors: `401`, `404` if missing or not owned by the caller, `422` malformed UUID.

### `PATCH /api/v1/projects/{project_id}`

- Implemented; requires bearer authentication and a UUID path parameter.
- Body must contain at least one of `project_name`, `description`, or `status`. Unknown fields are rejected. `description` may be set to `null`; project name and status may not be null. Status is `active` or `archived`.
- Success `200`: updated project resource.
- Errors: `401`, `404` if missing or not owned by the caller, `422` invalid or empty patch.

### `DELETE /api/v1/projects/{project_id}`

- Implemented; requires bearer authentication and a UUID path parameter.
- Success `204`: no body. Editable definitions cascade with the project; packing run history and snapshots are preserved under the existing foreign-key policies.
- Errors: `401`, `404` if missing or not owned by the caller.

Project create/list/read/update/delete derive ownership from the authenticated user's verified token identity. A client-supplied user ID is never trusted. IDs belonging to another user return the same `404` as missing resources.
## Measurement and validation rules

- Supported dimension units are `mm`, `cm`, `m`, and `in`; the create default is `cm`.
- The API stores and returns the submitted source dimensions and unit. Responses also include derived `canonical_dimensions_mm` values.
- Conversion uses `1 mm = 1 mm`, `1 cm = 10 mm`, `1 m = 1000 mm`, and `1 in = 25.4 mm` with `Decimal` arithmetic and no rounding.
- Source dimensions and optional weights must be positive finite decimals representable by `Numeric(12, 3)`: at most three meaningful fractional places and no value above `999999999.999`.
- Package quantity is an integer from 1 through 2147483647. Optional container availability is null or a positive integer in that range. Optional priority is null or a nonnegative integer in that range.
- Names are trimmed and must contain 1-160 characters. Fields absent from the existing models, such as description/category, are not accepted.

## Containers

All container routes require bearer authentication and an existing project owned by the authenticated user. A container ID must also belong to the requested project. Inaccessible and missing projects/containers both return `404`; malformed UUIDs return `422`.

### `GET /api/v1/projects/{project_id}/containers`

- Success `200`: array of container resources (no pagination yet).

### `POST /api/v1/projects/{project_id}/containers`

- Body: `container_name`, `length`, `width`, `height`; optional `unit`, `max_weight`, and `quantity_available`.
- Example: `{"container_name":"Pallet","length":100,"width":50,"height":30,"unit":"cm","max_weight":1200,"quantity_available":2}`.
- Success `201`: created container resource.

### `GET /api/v1/projects/{project_id}/containers/{container_id}`

- Success `200`: requested container resource.

### `PATCH /api/v1/projects/{project_id}/containers/{container_id}`

- Body must contain at least one known field. Omitted fields retain their values. Name, dimensions, and unit cannot be null; `max_weight` and `quantity_available` may be null to clear them.
- If `unit` changes, all three dimensions must be supplied in the same PATCH so the new interpretation is explicit.
- Example: `{"length":101.125,"max_weight":null}`.
- Success `200`: updated container resource; historical snapshots are unchanged.

### `DELETE /api/v1/projects/{project_id}/containers/{container_id}`

- Success `204`: no body. The source definition is deleted and snapshot data remains.

## Packages

All package routes require bearer authentication and an existing project owned by the authenticated user. A package ID must also belong to the requested project. Inaccessible and missing resources return `404`; malformed UUIDs return `422`.

### `GET /api/v1/projects/{project_id}/packages`

- Success `200`: array of package resources (no pagination yet).

### `POST /api/v1/projects/{project_id}/packages`

- Body: `package_name`, `length`, `width`, `height`, and `quantity`; optional `unit`, `weight`, `priority`, and `rotation_allowed`.
- Example: `{"package_name":"Carton A","length":20,"width":15,"height":10,"unit":"cm","quantity":4,"weight":1.25,"priority":0,"rotation_allowed":true}`.
- Success `201`: created package resource.

### `GET /api/v1/projects/{project_id}/packages/{package_id}`

- Success `200`: requested package resource.

### `PATCH /api/v1/projects/{project_id}/packages/{package_id}`

- Body must contain at least one known field. Omitted fields retain their values. Name, dimensions, unit, quantity, and rotation permission cannot be null; `weight` and `priority` may be null to clear them.
- If `unit` changes, all three dimensions must be supplied in the same PATCH so the new interpretation is explicit.
- Example: `{"quantity":8,"weight":null}`.
- Success `200`: updated package resource; historical snapshots are unchanged.

### `DELETE /api/v1/projects/{project_id}/packages/{package_id}`

- Success `204`: no body. The source definition is deleted, snapshot source references become null, and snapshot values remain.

Each resource response includes its original `length`, `width`, `height`, and `unit`, plus `canonical_dimensions_mm` with derived millimeter dimensions. The response does not replace or persist the source dimensions with converted values.

## Packing

### `POST /api/v1/projects/{project_id}/packing-runs`

- Auth: bearer; owner-scoped project UUID.
- Body: `container_id` UUID; `strategy` enum from available deterministic strategies; optional strategy `configuration` object with documented keys; optional `container_count_limit` positive integer.
- Success `202` for queued or `201` for synchronous completion: `{"id":"uuid","status":"completed","algorithm_name":"first_fit_decreasing","algorithm_version":"1.0","total_package_instances":12,"containers_used":2,"metrics":{"utilization_percentage":"74.20","unused_volume":"123456.000"}}`.
- Validation: all input dimensions/quantities positive; strategy available; configuration schema-valid; user owns project/container. Persist immutable input and strategy snapshot before returning.
- Errors: `401`, `404`, `422` invalid input/strategy, `503` engine/worker unavailable.

### `GET /api/v1/packing-runs/{run_id}`

- Auth: bearer; UUID path parameter; ownership inherited from run/project, with snapshots still retrievable after source deletion.
- Success `200`: run status, strategy/version/config summary, snapshot project/container names, counts, metrics if complete.
- Errors: `401`, `404`, `422` malformed UUID.

### `GET /api/v1/packing-runs/{run_id}/placements`

- Auth: bearer; UUID path parameter; optional `container_index`, `limit`, and `cursor`.
- Success `200`: `{"items":[{"package_name":"Carton A","item_index":0,"container_index":0,"position":{"x":"0.000","y":"0.000","z":"0.000"},"oriented_dimensions":{"length":"20.000","width":"15.000","height":"10.000"},"rotation_type":"XYZ"}],"next_cursor":null,"coordinate_system":{"x":"length","y":"width","z":"height"}}`.
- Unplaced instances are returned from a separate run-items/unplaced section or endpoint, never as placements.
- Errors: `401`, `404`, `422` invalid filters.

### `GET /api/v1/packing-runs/{run_id}/metrics`

- Auth: bearer; UUID path parameter.
- Success `200`: run totals and per-container computed volume, occupied volume, unused volume, utilization percentage, placed/unplaced counts, and optional weight use.
- Errors: `401`, `404`, `409` run result not complete.

## AI advisor

### `POST /api/v1/packing-runs/{run_id}/advisor`

- Auth: bearer; UUID path parameter; rate-limited.
- Body: optional `comparison_run_ids` list of UUIDs owned by the same user/project.
- Success `200`: `{"recommended_strategy":"first_fit_decreasing","explanation":"...","compared_runs":[{"run_id":"uuid","utilization_percentage":"74.20","unplaced_count":0}]}`. Recommendation must identify an available computed run; metrics are copied from persisted engine output.
- Errors: `401`, `404`, `409` incomplete run, `422` invalid comparison set, `503` advisor unavailable. Existing results remain accessible if AI is unavailable.

## Health endpoints

### `GET /api/v1/health`

- Auth: none; no parameters/body.
- Success `200`: `{"status":"ok","service":"packsmart-api"}`. Checks process liveness only.

### `GET /api/v1/health/database`

- Auth: none; no parameters/body.
- Success `200`: `{"status":"ok","service":"packsmart-api","database":"ok"}` after `SELECT 1`.
- Error `503`: generic database-unavailable response without connection details.
