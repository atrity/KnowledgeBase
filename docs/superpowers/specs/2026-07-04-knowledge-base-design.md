# Knowledge Base Software — Design Spec

**Date**: 2026-07-04
**Status**: Approved for implementation planning

## 1. Overview

A knowledge base web application where:
- **Viewers** (anonymous or logged in) can browse published pages publicly.
- **Editors** create and edit page content using a WYSIWYG HTML editor, and submit it for review.
- **Reviewers** review submitted content and approve, reject, or edit-then-publish it.
- **Admins** manage user accounts and role assignments, and can bypass review to publish directly.
- Any user account can hold multiple roles simultaneously (e.g. editor + reviewer, or reviewer + admin).

## 2. Tech Stack

- **Backend**: Python (latest stable), FastAPI, SQLModel, PostgreSQL. Dependency management and execution via **Poetry** (`poetry run uvicorn app.main:app --reload`).
- **Frontend**: Vue 3 + TypeScript, Vue Router, Pinia, Tailwind CSS 4. Vite dev server (`npm run dev`).
- **Storage**: S3-compatible object storage (MinIO for dev, AWS S3 for production) for uploaded images, configured entirely via environment variables.
- **Database**: External PostgreSQL instance (connection string supplied via `.env`); no docker-compose. Schema managed via SQLModel `create_all()` for v1 (no Alembic yet).
- **Auth**: JWT access tokens + DB-tracked, revocable refresh tokens.

## 3. Data Model

### User
- `id`, `email` (unique), `hashed_password`, `is_active`, `created_at`

### Role
- `id`, `name` (`editor`, `reviewer`, `admin`) — "viewer" is implicit for any request, not a stored role; anonymous or logged-in users with no elevated role are viewers.

### UserRole
- `user_id`, `role_id` — many-to-many join table. A user can hold any combination of `editor` / `reviewer` / `admin`.

### Page
- `id`, `slug` (unique), `title`, `parent_id` (nullable, self-referencing FK for tree structure), `tags` (array or join table), `created_by`, `created_at`, `meta_title` (nullable, SEO override for `<title>`), `meta_description` (nullable, SEO meta description)

### PageVersion
- `id`, `page_id` (FK), `content_html` (sanitized HTML from editor), `status` (`draft`, `pending_review`, `published`, `rejected`, `superseded`), `author_id`, `reviewer_id` (nullable), `reviewer_comment` (nullable), `version_number` (incrementing per page), `created_at`, `reviewed_at` (nullable)

Invariants:
- At most one `PageVersion` per `Page` has status `published` at any time (the live public version).
- At most one active draft-lineage version per `Page` at a time (`draft` / `pending_review` / `rejected`).
- Approved versions replace the current published version; the previous published version transitions to `superseded` (retained for history, not deleted).

### RefreshToken
- `id`, `user_id` (FK), `token_hash`, `expires_at`, `revoked_at` (nullable), `created_at`

## 4. Page Lifecycle & Review Workflow

1. Editor creates a page or edits an existing one → new `PageVersion` in `draft` status.
2. Editor submits for review → status becomes `pending_review`.
3. Reviewer (must not be the version's author) sees the pending queue and can:
   - **Reject with comment** (required) → status becomes `rejected` (author revises, resubmits).
   - **Edit + reject with comment** → reviewer's edits are saved to the version, status becomes `rejected`, author sees reviewer's changes and comment.
   - **Edit + publish** → reviewer's edits are saved, status becomes `published`; the prior published version (if any) becomes `superseded`.
4. **Admin bypass**: an admin may directly publish a draft/pending version without reviewer approval, following the same promote/supersede mechanics.
5. **Rollback**: an editor or admin may roll back a page to any `superseded` version. Rollback immediately re-promotes that version to `published` (no re-review required, since it was previously vetted) and the version it replaces becomes `superseded`.

## 5. Roles & Permissions

| Action | Viewer | Editor | Reviewer | Admin |
|---|---|---|---|---|
| View published pages | ✅ | ✅ | ✅ | ✅ |
| Create/edit own drafts | ❌ | ✅ | ✅* | ✅* |
| Submit for review | ❌ | ✅ | ✅* | ✅* |
| View pending review queue (others' submissions) | ❌ | ❌ | ✅ | ✅ |
| Approve / reject / edit submissions | ❌ | ❌ | ✅ | ✅ |
| Publish directly (bypass review) | ❌ | ❌ | ❌ | ✅ |
| Roll back to prior version | ❌ | ✅ (own pages) | ✅ | ✅ |
| Manage users & role assignments | ❌ | ❌ | ❌ | ✅ |

\* Users with reviewer/admin roles can also act as editors if they also hold that role, or implicitly via admin bypass.

**Self-review restriction**: a reviewer cannot approve/reject/edit-publish a `PageVersion` where they are also the `author_id`.

## 6. Authentication

- Login issues a short-lived JWT **access token** (used as `Authorization: Bearer` header for API calls) and a longer-lived **refresh token**.
- Refresh tokens are stored server-side (hashed) in the `RefreshToken` table, delivered to the client as an httpOnly cookie, and can be revoked (logout, password change, admin-forced revocation).
- Role checks are performed server-side on each request based on the authenticated user's current `UserRole` rows (not baked into the JWT), so role changes take effect immediately without waiting for token expiry.

## 7. Content Editing & Media

- Rich-text WYSIWYG editor (TipTap) in the frontend, with extensions for: headings/lists/links/bold-italic (base StarterKit), **images**, **embedded video** (YouTube/Vimeo/URL-based iframe embed, not raw file upload), and **tables**. Output is sanitized HTML stored in `PageVersion.content_html`.
- Backend sanitizes HTML server-side as well (defense in depth against stored XSS) before persisting — the sanitizer allowlist must include `<table>`/`<tr>`/`<td>`/`<th>` and `<iframe>` (scoped to trusted video-embed hosts only) in addition to standard rich-text tags.
- Image uploads within the editor go to S3-compatible storage via a backend upload endpoint; the editor embeds the resulting URL in the content. Video is embedded by URL (no file upload/transcoding in v1).
- **SEO**: the page editor UI exposes `meta_title` and `meta_description` fields (defaulting to the page title if left blank); the public page view renders these into `<title>` and `<meta name="description">` tags so pages are discoverable/indexable.

## 8. Content Organization & Search

- Pages form a hierarchical tree via `parent_id`, supporting wiki-style nested navigation.
- Pages also carry tags for cross-cutting filtering independent of tree position.
- Full-text search over published page titles/content/tags using PostgreSQL's built-in `tsvector`/`tsquery` full-text search — no external search infra for v1.

## 9. API Surface (high-level)

- `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`
- `GET /pages` (public, published only, supports tree/tag/search query params), `GET /pages/{slug}`
- `POST /pages`, `PUT /pages/{id}/draft`, `POST /pages/{id}/submit` (editor)
- `GET /review/queue`, `POST /review/{version_id}/approve`, `POST /review/{version_id}/reject`, `POST /review/{version_id}/edit-publish` (reviewer/admin)
- `POST /pages/{id}/rollback/{version_id}` (editor own pages / admin)
- `GET /admin/users`, `POST /admin/users`, `PATCH /admin/users/{id}/roles`, `PATCH /admin/users/{id}/deactivate` (admin)
- `POST /uploads/image` (authenticated, editor+)

## 10. Frontend Structure

**Routes**:
- Public: `/`, `/pages/:slug`, `/search`, `/login`
- Authenticated: `/editor` (create/edit own pages), `/review` (pending queue — visible only if user has reviewer role), `/admin` (user/role management — visible only if user has admin role)

**Pinia stores**: `auth` (current user, roles, tokens), `pages` (page tree, current page/version data), `review` (pending queue, review actions).

Route guards check the `auth` store's role list to gate `/review` and `/admin` sections; unauthorized access redirects to an appropriate fallback.

## 11. Dev Workflow

- Backend: Poetry-managed virtualenv. `poetry install`, `poetry run uvicorn app.main:app --reload`. Config (Postgres DSN, S3 endpoint/bucket/keys, JWT secrets) via `.env`.
- Frontend: `npm install`, `npm run dev` (Vite).
- No docker-compose — both Postgres and S3-compatible storage are external services the developer points the app at via `.env`.

## 12. Analytics & Reporting

New tables:
- **PageViewEvent**: `id`, `page_id` (FK), `viewed_at`. Inserted (fire-and-forget, no auth required) each time a published page is rendered publicly. Aggregated for a per-page view count.
- **Rating**: `id`, `page_id` (FK), `score` (1–5, or thumbs up/down — using 1–5 int for flexibility), `rated_at`, `session_id` (anonymous ratings allowed; no login required to rate). One rating per session per page (upsert on conflict).
- **FailedSearchQuery**: `id`, `query_text`, `result_count`, `searched_at`. Logged whenever a search (§8) returns zero (or below a low-result threshold) results, so admins can see what content is missing.

Admin-facing reports (under `/admin`, admin role only):
- Per-page metrics: view count, average rating, rating count — surfaced in the page tree/list view in the admin UI.
- **Failed searches report**: a table of `query_text` + frequency + last searched date, sorted by frequency, so admins know what content to add.

API additions:
- `POST /pages/{slug}/view` (public, increments view count) — or view count incremented server-side inside `GET /pages/{slug}` itself rather than a separate call. **Decision: increment inside `GET /pages/{slug}`** to avoid an extra round trip.
- `POST /pages/{slug}/rating` (public, body: `{score}`, keyed by session id cookie)
- `GET /admin/reports/pages` (admin — view counts + ratings per page)
- `GET /admin/reports/failed-searches` (admin — failed search log)

## 13. Explicit Out-of-Scope for v1

- Alembic migrations (using `create_all()` for now; can be added later without spec changes).
- Third-party/external search engines (Postgres FTS only).
- Notifications/email (e.g. notifying authors of review outcomes) — not specified, assumed in-app only via UI state.
- Video file upload/transcoding (embed-by-URL only, per §7).
