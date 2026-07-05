# Public Version History with Restricted Rollback (design)

**Date**: 2026-07-05
**Status**: Approved

## Problem

`PageView.vue` (the public page-detail route, `/pages/:slug`) shows a "Show version history" button that fetches `GET /pages/{page_id}/versions` — an endpoint gated to `editor`/`reviewer`/`admin` roles, restricted further to the page's owner or an admin/reviewer. In practice this means:
- A true anonymous visitor gets a 401 if this were ever reachable (it currently isn't wired to require auth on the frontend, but the backend blocks it).
- When a logged-in page owner (an editor) or an admin/reviewer views the page, they see the full version list **and** a "Roll back to this version" button.

The user wants two changes:
1. Anonymous/public visitors should be able to see the page's publication history — which versions were published, when, and by whom — without logging in.
2. "Roll back to this version" should only be available to a logged-in Reviewer or Admin — not the page's own editor/owner, and never to an anonymous visitor.

## Scope

In scope:
- New public endpoint, `GET /pages/{page_id}/version-history`, no authentication required, returning only `published`/`superseded` versions (the page's actual publication history) with `{id, version_number, status, created_at, published_by}` — `published_by` is the reviewer's email (from `PageVersion.reviewer_id`), or `null` if unset. No `content_html` is exposed (this is a history list, not a content diff viewer).
- `PageView.vue` switches from `GET /pages/{id}/versions` to the new public endpoint for its version-history display — this display now works identically for anonymous and logged-in visitors.
- `POST /pages/{page_id}/rollback/{version_id}`'s permission check changes: currently allows the page owner OR admin; changes to require `reviewer` OR `admin` role specifically (the page owner/editor no longer gets an exception).
- `VersionHistory.vue` shows "published by `<email>`" (or omits it if `null`) per version, and only renders the "Roll back to this version" button when the current user is authenticated with `reviewer` or `admin` role (checked via the `auth` store) — a client-side UX gate; the backend enforces the real restriction regardless.

Out of scope:
- Any change to `GET /pages/{page_id}/versions` (the existing auth-gated endpoint) — it continues to serve its current purpose (loading full version data, including `content_html`, for the content-editing flow in `EditPageView`/`editor` store). Untouched.
- Any change to draft/pending_review/rejected version visibility — those remain invisible to the public endpoint entirely, and unaffected on the existing internal endpoint.
- Any change to who can view the existing internal `/versions` endpoint (still owner-or-admin/reviewer, unrelated to this work).

## Backend changes

### `GET /pages/{page_id}/version-history`

`backend/app/api/pages.py`, new endpoint, no `Depends(get_current_user)` — fully public:
- 404 if the page doesn't exist.
- Queries `PageVersion` where `page_id` matches and `status` is `published` or `superseded`, ordered by `version_number` descending (same ordering as the existing `/versions` endpoint).
- For each version, resolves `published_by` by looking up `User.email` via `reviewer_id` (`None` if `reviewer_id` is `None`).
- Response: `{"version_history": [{"id", "version_number", "status", "created_at", "published_by"}]}`.

### `rollback` permission change

`backend/app/api/pages.py`, `rollback`: replace the current check —
```python
if page.created_by != user.id:
    if "admin" not in get_user_roles(session, user.id):
        raise HTTPException(status_code=403, detail="Only the page owner or an admin can roll back")
```
— with a role-only check:
```python
roles = get_user_roles(session, user.id)
if not ({"admin", "reviewer"} & roles):
    raise HTTPException(status_code=403, detail="Only a reviewer or admin can roll back")
```
The route's existing `require_roles("editor", "reviewer", "admin")` dependency stays as-is (an editor can still reach the endpoint and get a clean 403, rather than being blocked earlier with a different error shape) — the additional in-function check is what actually enforces reviewer/admin-only.

## Frontend changes

### `stores/pages.ts`
- Add `fetchPublicVersionHistory(pageId: number)` → `GET /pages/{pageId}/version-history`, returns `response.data.version_history`. Leaves `fetchVersionHistory` (the existing `/versions` call) untouched — different endpoint, different consumer scope, per the "no new endpoint's frontend action replaces an existing one" note above (only `PageView.vue`'s *usage* changes, not the store's existing method surface for other consumers).

### `views/PageView.vue`
- `loadVersionHistory()` calls `pagesStore.fetchPublicVersionHistory(...)` instead of `pagesStore.fetchVersionHistory(...)`.
- No other changes — the "Show version history" button and `<VersionHistory>` usage stay the same shape; `handleRollback` is unchanged (still calls `pagesStore.rollback`, which will now 403 server-side for non-reviewer/admin users if they were ever able to see the button, per the next change).

### `components/VersionHistory.vue`
- `VersionSummary` gains `published_by: string | null`.
- Template shows `— published by {{ version.published_by }}` after the existing status/date text, only when `published_by` is truthy.
- Import `useAuthStore` and compute `canRollback = computed(() => authStore.hasRole("reviewer") || authStore.hasRole("admin"))`. The existing `v-if="version.status === 'superseded'"` on the rollback button becomes `v-if="version.status === 'superseded' && canRollback"`.

## Data flow summary

1. Any visitor (anonymous or logged in) opens a published page and clicks "Show version history" → `GET /pages/{id}/version-history` (no auth) → list of published/superseded versions with who-published-it.
2. If the visitor is logged in as a reviewer or admin, the "Roll back to this version" button appears next to any `superseded` entry; anyone else (anonymous, editor, or a logged-in reviewer/admin viewing a version that isn't superseded) sees only the read-only entry.
3. Clicking rollback still calls the existing `POST /pages/{id}/rollback/{version_id}`, now enforcing reviewer/admin-only server-side — a 403 for anyone else who somehow reaches it (e.g. via direct API call bypassing the UI gate).

## Testing

- Backend: pytest for `GET /pages/{id}/version-history` — no-auth access succeeds, only published/superseded versions returned (draft/pending_review/rejected excluded), `published_by` correctly resolves the reviewer's email or `None`; `rollback` permission tests updated/added — an editor who owns the page is now rejected with 403 (previously allowed), a reviewer who doesn't own the page succeeds (previously would have been rejected unless also admin), admin unchanged.
- Frontend: `pages` store test for `fetchPublicVersionHistory`; `VersionHistory.vue` tests for `published_by` rendering and the `canRollback` gate (reviewer/admin sees the button on a superseded version, an anonymous/editor-role user does not); `PageView.vue`/its test updated to assert the new store method is called.
