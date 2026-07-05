# Review Queue: List + Split-Pane Detail (design)

**Date**: 2026-07-05
**Status**: Approved

## Problem

`ReviewView` currently renders every pending-review submission fully expanded on one page — a `RichTextEditor` plus a comment box plus three action buttons, repeated once per queue item. A reviewer has to scroll past every other pending page's full editor just to find the one they want to act on, and there's no way to see who submitted what or when without opening each editor.

The user wants a two-step flow instead: a list of pages awaiting review (title, submitter, submitted date), and clicking "Action" on a row takes the reviewer to a dedicated page for that submission with a split view — the HTML editor on one side, a live-rendered preview of the same content on the other.

## Scope

In scope:
- A `submitted_at` timestamp on `PageVersion`, set when a draft is submitted for review (existing `created_at` reflects draft creation, not submission, and can predate it if the draft was edited first).
- `GET /review/queue` enriched with page title/slug, submitter email, and `submitted_at`.
- `GET /review/{version_id}` — single-version detail fetch, supporting direct navigation/reload of the detail page, with the same reviewability checks as the existing action endpoints.
- `ReviewView.vue` becomes a list (title, submitter, submitted date, Action link).
- New route `/review/:versionId` and `ReviewDetailView.vue`: split pane (editor left, live rendered-HTML preview right), reviewer comment box, and the three existing actions (Reject / Edit+Reject / Edit+Publish), scoped to one version.

Out of scope:
- Any change to the reject/edit-reject/edit-publish business logic itself (statuses, permissions, publish/supersede behavior) — only how the reviewer navigates to and views a submission changes.
- Pagination/sorting/filtering of the queue list (current scale doesn't need it).
- Changes to the editor/author-facing submission flow.

## Backend changes

### 1. `PageVersion.submitted_at`

`backend/app/models/page.py`: add `submitted_at: datetime | None = Field(default=None)` to `PageVersion`. No Alembic — picked up by `create_all()` on next `init_db()`.

### 2. Set `submitted_at` on submit

`backend/app/api/pages.py`, `submit_for_review`: when the draft's status flips to `"pending_review"`, also set `draft.submitted_at = datetime.now(timezone.utc)`.

### 3. Enriched `GET /review/queue`

`backend/app/api/review.py`, `review_queue`: for each pending `PageVersion` (existing query unchanged: `status == "pending_review"` and `author_id != reviewer.id`), join in the owning `Page` (`title`, `slug`) and the author `User` (`email`). Response shape:
```json
{"queue": [{"id": 1, "page_id": 2, "page_title": "...", "page_slug": "...", "content_html": "...", "author_email": "...", "submitted_at": "2026-07-05T09:30:00Z"}]}
```

### 4. `GET /review/{version_id}`

New endpoint, same role gate (`reviewer`, `admin`) and same reviewability check as the existing action endpoints (reuse `_get_reviewable_version`: 404 if not pending_review, 403 if the reviewer is the author). Returns the same enriched shape as one queue item: `{"version": {"id", "page_id", "page_title", "page_slug", "content_html", "author_email", "submitted_at"}}`. This lets the detail page work on a hard reload or a shared link, not only when navigated from the list.

## Frontend changes

### `stores/review.ts`
- Extend `PendingVersion` with `page_title: string`, `page_slug: string`, `author_email: string`, `submitted_at: string`.
- Add `fetchVersion(versionId: number)` → `GET /review/{versionId}`, returning the single enriched version (does not mutate `queue`).
- `reject`/`editReject`/`editPublish` unchanged.

### `views/ReviewView.vue` (list)
- Renders a table: Page title, Submitter (`author_email`), Submitted date (`formatDateTime(submitted_at)`, reusing the existing `dateFormat` util), and an "Action" link (`router-link` to `/review/${version.id}`) per row.
- No editor, no action buttons, no comment box on this page anymore — those move to the detail page.
- "No pending submissions." empty state preserved.

### `views/ReviewDetailView.vue` (new)
- Route `/review/:versionId`, same `meta: { requiresRole: "reviewer" }` guard as the current `/review` route.
- On mount, calls `reviewStore.fetchVersion(route.params.versionId)`. If the fetch 404s/403s (already reviewed by someone else, or not found), shows an inline error with a link back to `/review`.
- Layout: two side-by-side panes (`grid grid-cols-2 gap-4` or similar). Left: `RichTextEditor v-model="editedContent"`, initialized from the fetched version's `content_html`. Right: a live-updating rendered preview — a `div` bound via `v-html="editedContent"` (the same ref the editor writes to, so it updates as the reviewer types; no separate sanitization step needed here since this is an authenticated reviewer's own in-browser preview of content they're actively editing, not persisted or served to other users until an action is taken).
- Below the panes: reviewer comment textarea, and the three action buttons, calling `reviewStore.reject`/`editReject`/`editPublish` with `route.params.versionId` and the current `editedContent`/comment. On success, `router.push("/review")`.
- Page title/submitter/submitted-date shown above the panes for context.

### `router/index.ts`
- Add `{ path: "/review/:versionId", name: "review-detail", component: ReviewDetailView, meta: { requiresRole: "reviewer" } }`.

## Data flow summary

1. Reviewer opens `/review` → `fetchQueue()` → list renders title/submitter/date per pending version.
2. Clicks "Action" on a row → navigates to `/review/:versionId`.
3. Detail page calls `fetchVersion(versionId)` → loads content into the editor; preview pane mirrors it live.
4. Reviewer edits (optional), adds a comment (required for reject), clicks one of the three actions → store action fires → on success, navigate back to `/review`, where the now-resolved version no longer appears in the queue.

## Testing

- Backend: pytest for `submitted_at` being set on submit; `GET /review/queue` returning the enriched fields; `GET /review/{version_id}` happy path, 404 for non-pending, 403 for own submission, 403 for non-reviewer role.
- Frontend: `review` store tests for `fetchVersion` and the extended `PendingVersion` shape; `ReviewView` test asserting the list renders title/submitter/date and an Action link per row (no editor/buttons on this page); `ReviewDetailView` test asserting content loads into the editor, the preview pane reflects editor edits live, and each action button calls the right store method with `route.params.versionId` before navigating back to `/review`.
