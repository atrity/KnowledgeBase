# Page Add/Edit as Dedicated Pages, with Full-Field Editing (design)

**Date**: 2026-07-05
**Status**: Approved

## Problem

Both `/editor` and `/admin/pages` currently open `AddPageModal`/`EditPageModal` as overlay modals to create or edit a page. This matches the reviewer's *old* pattern before it was redesigned into a dedicated `/review/:versionId` page. The user wants the same treatment here: Add Page and Edit Page become their own full pages, not modals.

Separately, `EditPageModal` today only edits a page's HTML content — title, slug, parent, and SEO fields are fixed after creation. The user wants full-field editing: title, slug, parent, and meta title/description should all be editable, alongside content, in one combined save.

## Scope

In scope:
- New routes: `/editor/new`, `/editor/:pageId/edit` (role: editor) and `/admin/pages/new`, `/admin/pages/:pageId/edit` (role: admin) — four routes, two shared view components.
- `AddPageModal.vue`/`EditPageModal.vue` are retired (deleted) — once both consumers (`EditorView`, `AdminPagesView`) move to the new pages, nothing else uses them.
- New `PUT /pages/{page_id}` backend endpoint to update `title`/`slug`/`parent_id`/`meta_title`/`meta_description` on the `Page` row itself (distinct from `PUT /pages/{page_id}/draft`, which continues to handle `content_html` on the `PageVersion`).
- Same permission rule for the new endpoint as already exists for content editing: an editor may only edit a page they created; admin/reviewer may edit any page.
- Slug auto-sync on the Edit page (editing Title re-derives Slug, same as Add Page) unless the user has manually touched the Slug field first.
- Save Draft / Submit for Review on the Edit page save metadata and content together, in one action.

Out of scope:
- Any change to the `PageVersion`/review workflow itself (draft → pending_review → published/rejected) — this is purely about which fields are editable and how the editing UI is presented.
- Tags editing (not exposed in the current Add/Edit forms; stays that way).
- Any change to `ReviewDetailView` (the pattern this work is modeled on) or the reject/edit-reject/edit-publish actions.

## Backend changes

### `PUT /pages/{page_id}`

`backend/app/api/pages.py`, new endpoint:
- Role gate: `editor`, `reviewer`, `admin` (same as the other page-mutation endpoints).
- Permission check: identical shape to `update_draft`'s relaxed check — allowed if `page.created_by == user.id`, or the caller has `admin`/`reviewer` role; otherwise 404 (consistent with how `update_draft` reports permission failures as 404, not 403, to avoid leaking page existence).
- Request body: `title: str`, `slug: str`, `parent_id: int | None`, `meta_title: str | None`, `meta_description: str | None` (new `UpdatePageDetailsRequest` schema).
- Slug uniqueness: if the new slug differs from the page's current slug and another page already has it, 409 (same conflict behavior as `create_page`, just excluding the page being edited).
- Updates and returns the `Page` row: `{"page": <updated Page>}`.

## Frontend changes

### `router/index.ts`
Four new routes, each carrying a `meta.backTo` used by the view for its back-link and post-save redirect:
- `/editor/new` → `AddPageView.vue`, `meta: { requiresRole: "editor", backTo: "/editor" }`
- `/editor/:pageId/edit` → `EditPageView.vue`, `meta: { requiresRole: "editor", backTo: "/editor" }`
- `/admin/pages/new` → `AddPageView.vue`, `meta: { requiresRole: "admin", backTo: "/admin/pages" }`
- `/admin/pages/:pageId/edit` → `EditPageView.vue`, `meta: { requiresRole: "admin", backTo: "/admin/pages" }`

### `views/AddPageView.vue` (new, replaces `components/AddPageModal.vue`)
Full-page version of the current modal's content: title/slug (auto-slug)/parent combobox/meta fields/content editor+live-preview/Save Draft+Submit for Review, minus the overlay chrome. On success, navigates to `route.meta.backTo`. A "← Back" link (also to `backTo`) at the top, matching `ReviewDetailView`'s pattern.

### `views/EditPageView.vue` (new, replaces `components/EditPageModal.vue`)
Full-page version with the *same field set as `AddPageView`* now added: title, slug (auto-syncing from title unless manually touched — tracked the same way `AddPageModal` already tracks `slugTouched`, reset appropriately when the page's existing data loads so an untouched load doesn't immediately overwrite the loaded slug), parent combobox, meta title/description, plus the existing content editor+live-preview and pending-review gating (unchanged: `Save Draft`/`Submit for Review` disabled with a notice when the loaded draft is `pending_review`).
- On mount: fetches the page's current metadata (needs the full `Page` row — see note below) and its content the same way `EditPageModal` already does (`fetchVersions`, branching to `createDraftFromPublished` if only a published version exists).
- Save Draft / Submit for Review call the new `updatePageDetails(pageId, {...})` store action *and* the existing content-save flow together, then navigate to `backTo`.

Note: the page list (`myPages`/`allPages`) only carries `{id, slug, title, parent_id, status}` — not `meta_title`/`meta_description`. `EditPageView` will fetch the full page record via the existing public `GET /pages/{slug}` shape is insufficient (it's slug-based and published-only); instead, reuse `GET /pages/mine`/`GET /pages/all`'s already-loaded row for `title`/`slug`/`parent_id`, and separately fetch `meta_title`/`meta_description` — simplest is for the new `PUT /pages/{page_id}` endpoint's sibling read to come from the page list the caller already has in the store (passed in via a route param plus the store's cached row) rather than adding a new GET endpoint solely for this. Since `parent_id`/`title`/`slug` are already in the store's cached page list, and `meta_title`/`meta_description` are the only missing fields, add those two to the enrichment shape already returned by `GET /pages/all` and `GET /pages/mine` (both already loop over every page's row — adding two more fields to the same response is a small, contained backend change, not a new endpoint).

### `stores/editor.ts`
Add `updatePageDetails(pageId: number, payload: {title, slug, parent_id, meta_title, meta_description})` → `PUT /pages/{pageId}`.

### `views/EditorView.vue` / `views/AdminPagesView.vue`
"Add Page" button becomes a `router-link` to `new` (relative to the current route, i.e. `/editor/new` or `/admin/pages/new`). Each row's "Edit" button becomes a `router-link` to `:pageId/edit`. No more modal open/close state (`showAddModal`, `editingPage` refs removed); no more `onPageChanged` refetch-on-modal-close (the new pages navigate away entirely, so the list view will refetch naturally via `onMounted` the next time it's visited, matching how `ReviewView` already refetches its queue on navigation).

## Data flow summary

1. User on `/editor` or `/admin/pages` clicks "Add Page" → navigates to `.../new`.
2. Fills the form (title auto-fills slug, parent picked from the full tree, content typed with live preview) → Save Draft or Submit for Review → `POST /pages` (+ optionally `submitForReview`) → navigate back to the list.
3. User clicks "Edit" on a row → navigates to `.../:pageId/edit`.
4. Page loads the cached row's `title`/`slug`/`parent_id`/`meta_title`/`meta_description` (from `allPages`/`myPages`, now enriched) plus its content (via `fetchVersions`/`createDraftFromPublished` as today) → user edits any field → Save Draft or Submit for Review → `PUT /pages/{id}` (metadata) then `PUT /pages/{id}/draft` (content) [+ optionally `submitForReview`] → navigate back to the list.

## Testing

- Backend: pytest for `PUT /pages/{page_id}` — happy path updates all fields, 409 on slug conflict with another page, 404 for a non-owner editor, success for admin/reviewer editing someone else's page. Extend `GET /pages/all`/`GET /pages/mine` tests to assert `meta_title`/`meta_description` are present in each row.
- Frontend: `editor` store test for `updatePageDetails`; `AddPageView`/`EditPageView` component tests covering the same scenarios `AddPageModal.test.ts`/`EditPageModal.test.ts` covered (auto-slug, pending-review gating, preview pane) plus new tests for the metadata fields loading and saving together with content; `EditorView`/`AdminPagesView` tests updated to assert `router-link`s instead of modal-open assertions.
