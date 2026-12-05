# PackSmart API Specification

## Conventions

- Base path: `/api/v1`; JSON request and response bodies unless noted.
- UUIDs use canonical string representation. Dimensions are positive decimal values with an explicit unit (`mm`, `cm`, `m`, `in`).
- Phase 3 authentication and project endpoints are implemented; container, package, packing, metrics, and advisor sections remain planned contracts.
- Protected Phase 3 routes require `Authorization: Bearer <access-token>`. Project lookup is always owner-scoped.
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
## Containers

### `GET /api/v1/projects/{project_id}/containers`

- Auth: bearer; owner-scoped project UUID; `limit`/`cursor` query.
- Success `200`: `{"items":[{"id":"uuid","container_name":"Van 1","length":"120.000","width":"90.000","height":"100.000","unit":"cm","max_weight":null,"quantity_available":1}],"next_cursor":null}`.
- Errors: `401`, `404`, `422` invalid pagination/UUID.

### `POST /api/v1/projects/{project_id}/containers`

- Auth: bearer; owner-scoped project UUID.
- Body: `container_name` 1–160 chars; positive decimal `length`, `width`, `height`; `unit`; optional positive `max_weight`; optional positive integer `quantity_available`.
- Success `201`: container definition resource.
- Errors: `401`, `404`, `422` nonpositive/invalid dimensions, unit, or quantity.

### `PUT /api/v1/containers/{container_id}`

- Auth: bearer; UUID path parameter and owner-scoped parent check.
- Body: nonempty patch of the create fields; changing unit requires all dimensions to be resubmitted together.
- Success `200`: updated definition; old run snapshots remain unchanged.
- Errors: `401`, `404`, `422` invalid dimensions/fields.

### `DELETE /api/v1/containers/{container_id}`

- Auth: bearer; UUID path parameter and owner-scoped parent check.
- Body: none.
- Success `204`: definition removed; run snapshots retain copied data.
- Errors: `401`, `404`.

## Packages

### `GET /api/v1/projects/{project_id}/packages`

- Auth: bearer; owner-scoped project UUID; `limit`/`cursor` query.
- Success `200`: `{"items":[{"id":"uuid","package_name":"Carton A","length":"20.000","width":"15.000","height":"10.000","unit":"cm","weight":null,"quantity":4,"priority":null,"rotation_allowed":true}],"next_cursor":null}`.
- Errors: `401`, `404`, `422` invalid pagination/UUID.

### `POST /api/v1/projects/{project_id}/packages`

- Auth: bearer; owner-scoped project UUID.
- Body: `package_name` 1–160 chars; positive decimal dimensions; `unit`; positive integer `quantity`; optional positive `weight`; optional nonnegative integer `priority`; boolean `rotation_allowed`.
- Success `201`: package definition resource.
- Errors: `401`, `404`, `422` invalid dimensions/quantity/rotation.

### `PUT /api/v1/packages/{package_id}`

- Auth: bearer; UUID path parameter and owner-scoped parent check.
- Body: nonempty patch of package fields; unit changes require all dimensions together.
- Success `200`: updated definition; existing runs retain old dimensions/quantity snapshots.
- Errors: `401`, `404`, `422` invalid patch.

### `DELETE /api/v1/packages/{package_id}`

- Auth: bearer; UUID path parameter and owner-scoped parent check.
- Body: none.
- Success `204`: definition removed; run item source references become null, snapshots remain.
- Errors: `401`, `404`.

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
