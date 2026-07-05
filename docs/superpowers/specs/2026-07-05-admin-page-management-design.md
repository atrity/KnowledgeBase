# Admin Page Management: Add Page + Edit Page (design)

**Date**: 2026-07-05
**Status**: Approved

## Problem

`/admin/pages` currently only shows a page-metrics table (views/ratings). There is no way, from the frontend, to:
- see a list of all pages (draft or published) with their hierarchy,
- create a new page with HTML content and an arbitrary parent page, or
- edit the content of an existing page.

The backend already supports parent-scoped page creation (`CreatePageRequest.parent_id`), but the frontend's `/editor` route (a) requires the `editor` role specifically, not `admin`, and (b) has no parent selector. There is also no endpoint that returns *all* pages regardless of publish status — `GET /pages` only returns pages with a published version — so neither an admin page list nor a parent picker can currently see drafts.

## Scope

In scope:
- Admin-visible list of all pages (any status) with hierarchy, on `/admin/pages`.
- "Add Page" modal: title, auto-slug (editable), searchable parent-page combobox (any existing page, any depth), HTML content via the existing `RichTextEditor`, optional meta title/description, Save Draft / Submit for Review.
- "Edit Page" modal: edit the HTML content of an existing page's active draft-lineage version, or start a new draft if only a published version exists.
- Admins and reviewers can edit/submit any page's draft, not just their own (editors remain restricted to drafts they authored).

Out of scope (explicit, to avoid creep):
- Editing a page's title, slug, parent, or tags after creation — only content is editable via this feature.
- Deleting pages.
- Any change to the public-facing `/pages/:slug` or `HomeView` tree rendering.

## Backend changes

All in `backend/app/api/pages.py` unless noted.

### 1. `GET /pages/all`

- Role: `editor`, `reviewer`, `admin` (via `require_roles`).
- Returns every `Page` row: `id`, `slug`, `title`, `parent_id`, plus a computed `status` field per page:
  - `"published"` if a `published` version exists,
  - else the status of the active draft-lineage version (`draft` / `pending_review` / `rejected`) if one exists,
  - else `"no_content"` (a `Page` row was created but its only version was somehow removed — defensive fallback, should not normally occur since `create_page` always creates an initial draft version).
- Response shape: `{"pages": [{"id", "slug", "title", "parent_id", "status"}, ...]}`.
- Implementation: for each `Page`, look up its versions (reuse `_active_draft` / `_published_version` helpers already in the module).

### 2. Relax author checks on `update_draft` and `submit_for_review`

Current check:
```python
if not draft or draft.author_id != user.id:
```
New check — allow if the caller is the author, OR the caller has `admin` or `reviewer` role:
```python
roles = get_user_roles(session, user.id)
if not draft or (draft.author_id != user.id and not ({"admin", "reviewer"} & roles)):
```
Applies to both `update_draft` (line ~70) and `submit_for_review` (line ~91). Editors keep the existing author-only restriction.

### 3. Relax `list_versions` ownership check

Current:
```python
if page.created_by != user.id and "admin" not in get_user_roles(session, user.id):
```
New:
```python
roles = get_user_roles(session, user.id)
if page.created_by != user.id and not ({"admin", "reviewer"} & roles):
```
This is required so reviewers can actually see version history for pages they don't own — otherwise the relaxation in #2 would be unreachable for them through this UI.

### 4. `POST /pages/{page_id}/new-draft`

- Role: `editor`, `reviewer`, `admin`.
- 404 if the page doesn't exist.
- 409 if `_active_draft(session, page_id)` already returns a version (an active draft-lineage version already exists — use that instead).
- 404 if there's no published version either (nothing to branch a new draft from).
- Otherwise: create a new `PageVersion` with `content_html` copied from the published version, `status="draft"`, `author_id=<current user>`, `version_number = <max existing version_number for this page> + 1`.
- Returns `{"version": <new version>}`.

## Frontend changes

### `stores/pages.ts`
- Add `allPages: PageSummary[]` (reuse existing `PageSummary` interface, it already has `status`-agnostic shape — extend it with optional `status?: string`) to state.
- Add `fetchAllPages()` action calling `GET /pages/all`, storing into `allPages`.

### `stores/editor.ts`
- Extend `CreatePagePayload` with `parent_id?: number | null` (backend already accepts it).
- Add `fetchVersions(pageId: number)` → `GET /pages/{pageId}/versions`.
- Add `createDraftFromPublished(pageId: number)` → `POST /pages/{pageId}/new-draft`.
- Keep `updateDraft` / `submitForReview` as-is (already generic over `pageId`, no author assumption baked into the frontend).

### `components/ParentPageCombobox.vue` (new)
- Props: `pages: PageSummary[]`, `modelValue: number | null`.
- Computes a flattened, depth-sorted display list from `pages` (walk `parent_id` chains; root pages first, children indented under parents, e.g. `"— "` prefix repeated per depth level).
- Renders a text input with a filtered dropdown list (client-side substring match on title); selecting an item emits `update:modelValue` with that page's `id`; a "(No parent — top-level)" option emits `null`.
- No new dependency — plain Vue, filtered array + `v-show`/click-outside-to-close.

### `components/AddPageModal.vue` (new)
- Props: `pages: PageSummary[]` (for the combobox); emits `close` and `created`.
- Fields: title (text input), slug (text input, auto-populated by kebab-casing `title` on input unless the user has manually edited slug already — track a `slugTouched` flag), `ParentPageCombobox`, `RichTextEditor` (content), meta title/description (optional).
- Actions: "Save Draft" → `editorStore.createPage({..., parent_id})`; "Submit for Review" → create then immediately `submitForReview`. On success, emit `created` (parent refetches `allPages`) and `close`.

### `components/EditPageModal.vue` (new)
- Props: `page: { id: number; title: string; status: string }`; emits `close`, `updated`.
- On mount: call `editorStore.fetchVersions(page.id)`.
  - If an active draft-lineage version exists (`draft`/`pending_review`/`rejected`), load its `content_html` into the editor.
  - Else (only `published` exists): call `editorStore.createDraftFromPublished(page.id)`, then load the returned version's content.
- `RichTextEditor` bound to the loaded content.
- Actions: "Save Draft" → `editorStore.updateDraft(page.id, content)`; "Submit for Review" → save then `editorStore.submitForReview(page.id)`. On success, emit `updated` + `close`.

### `views/AdminPagesView.vue`
- On mount, also call `pagesStore.fetchAllPages()` (in addition to existing `adminStore.fetchPageMetrics()`).
- Add an "Add Page" button above the existing metrics table, toggling `AddPageModal` visibility.
- Add a page list section (indented tree by `parent_id` depth, same traversal logic conceptually as the combobox) showing title, slug, and a status badge (color-coded: published=green, pending_review=amber, draft/rejected=gray/red, no_content=gray). Each row has an "Edit" button opening `EditPageModal` for that page.
- Keep the existing Page Metrics table below, unchanged.

## Data flow summary

1. Admin opens `/admin/pages` → `fetchAllPages()` + `fetchPageMetrics()` fire in parallel.
2. "Add Page" → modal opens with `allPages` already available for the combobox → create → refetch `allPages`.
3. "Edit" on a row → modal opens → fetch versions → (maybe create new draft from published) → edit → save/submit → refetch `allPages` (status badge updates).

## Testing

- Backend: pytest cases for `/pages/all` (returns all statuses, correct computed status), relaxed author checks on `update_draft`/`submit_for_review`/`list_versions` (reviewer/admin can act on others' drafts, editor still blocked on others'), and `/pages/{id}/new-draft` (happy path, 409 when active draft exists, 404 when no published version).
- Frontend: component tests for `ParentPageCombobox` (indentation/filtering), `AddPageModal` (parent_id passed through on create), `EditPageModal` (branches on existing-draft vs published-only), and an `AdminPagesView` test asserting the Add Page button and list render.
