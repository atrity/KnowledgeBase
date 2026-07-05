# Editor Page List, Live Preview Everywhere, and Upload Fix (design)

**Date**: 2026-07-05
**Status**: Approved

## Problem

Three related gaps in the editor experience:

1. `/editor` is a bare "Create Page" form with no list — an editor has no way to see the pages they've created, or to edit one they already made. Admins and reviewers already have list-based workflows (`/admin/pages`, `/review`); editors don't.
2. When editing HTML content (creating a new page or editing an existing one), there's no live preview of the rendered output — the reviewer's detail screen (`/review/:versionId`) already has a split-pane editor+preview, but the same content-editing modals used elsewhere (`AddPageModal`, `EditPageModal`) don't.
3. Image upload (`RichTextEditor`'s "Image" toolbar button → `POST /uploads/image`) doesn't work. Root cause investigated: the backend's `upload_file()` correctly calls a MinIO (S3-compatible) client configured via `backend/.env` (`S3_ENDPOINT_URL=http://localhost:9000`, `minioadmin`/`minioadmin` credentials, bucket `knowledge-base-uploads`), but no such service has ever been running locally — there's no docker-compose file in the repo to start one. This is an infrastructure gap, not an application bug (the backend's own test, `test_upload_image_returns_url`, mocks `upload_file` and already passes).

## Scope

In scope:
- `GET /pages/mine` backend endpoint, scoped to pages the calling user created.
- `myPages`/`fetchMyPages` in the `pages` Pinia store.
- `EditorView.vue` replaced with a page list (title, status badge, Edit button) sourced from `myPages`, plus an "Add Page" button — reusing `AddPageModal`, `EditPageModal`, and `ParentPageCombobox` exactly as they exist today (auto-slug, parent selection spanning the *entire* page tree via `fetchAllPages`, Save Draft / Submit for Review already built in).
- Split-pane live preview added to `AddPageModal` and `EditPageModal` (both, for all roles that use them — admin and editor alike): editor on the left, a `v-html`-bound preview mirroring the same content ref live on the right, matching the pattern already proven in `ReviewDetailView`.
- `docker-compose.yml` running MinIO on port 9000 with the existing `.env` credentials, plus a one-shot init step to create the `knowledge-base-uploads` bucket, so `docker compose up -d` makes image upload work for local dev.

Out of scope:
- Any change to `AdminPagesView`'s own page list or its Page Metrics table (unaffected — it already lists all pages; this work only adds the analogous *editor*-scoped list).
- Any change to `ReviewDetailView` (its existing split-pane preview is the reference pattern, not something this work modifies).
- Backend upload code itself (`app/api/uploads.py`, `app/services/storage.py`) — already correct and already tested; only the missing local infrastructure is being added.
- Any change to what "Save Draft" vs. "Submit for Review" mean — both remain available on every edit, exactly as they are today.

## Backend changes

### `GET /pages/mine`

`backend/app/api/pages.py`, new endpoint alongside `GET /pages/all`: same role gate (`editor`, `reviewer`, `admin`), same enrichment/status-computation logic as `list_all_pages`, but filtered to `Page.created_by == user.id`. Response shape identical to `/pages/all`: `{"pages": [{"id", "slug", "title", "parent_id", "status"}]}`.

### `docker-compose.yml`

New file at the repo root:
- A `minio` service (image `minio/minio`), exposing port 9000 (API) and 9001 (console), with `MINIO_ROOT_USER=minioadmin` / `MINIO_ROOT_PASSWORD=minioadmin` matching `backend/.env`'s existing `S3_ACCESS_KEY`/`S3_SECRET_KEY`, and a named volume for persistence.
- A one-shot `minio-init` service (image `minio/mc`) that depends on `minio`, waits for it to be healthy, configures an `mc` alias, and runs `mc mb --ignore-existing local/knowledge-base-uploads` to create the bucket, then exits.

## Frontend changes

### `stores/pages.ts`
- Add `myPages: PageSummary[]` to state.
- Add `fetchMyPages()` action calling `GET /pages/mine`, storing into `myPages` (mirrors the existing `fetchAllPages`/`allPages` pair exactly).

### `components/AddPageModal.vue` and `components/EditPageModal.vue`
- Wrap the existing `<RichTextEditor v-model="content" />` in a `grid grid-cols-2 gap-4` alongside a new preview pane: a `div` with `v-html="content"` (same ref the editor writes to, so it updates live as the reviewer/editor types — same reasoning as `ReviewDetailView`: this is the authenticated user's own in-browser preview of content they're actively editing, not persisted or served to anyone else until an action is taken).
- No changes to any of the existing logic (slugify, `handleSaveDraft`, `handleSubmitForReview`, `isPendingReview` gating, etc.) — this is a template-only addition.
- New `data-testid`s: `add-page-preview` (in `AddPageModal`) and `edit-page-preview` (in `EditPageModal`), analogous to `ReviewDetailView`'s `review-detail-preview`.

### `views/EditorView.vue`
Replaced in full (the current file is a standalone create form with no list) with a page-list view modeled on `AdminPagesView.vue`'s page-list section, minus the Page Metrics table:
- On mount, calls `pagesStore.fetchMyPages()` (for the visible row list) and `pagesStore.fetchAllPages()` (so `AddPageModal`'s parent combobox can offer the full tree, not just the editor's own pages — an editor should be able to nest a new page under a category someone else created).
- "Add Page" button opens `AddPageModal` with `:pages="pagesStore.allPages"`.
- Row list (same depth-indented tree-walk pattern as `AdminPagesView`) sourced from `pagesStore.myPages`, each row showing title, status badge, and an "Edit" button opening `EditPageModal` for that page.
- On `created`/`updated` from either modal, refetch `myPages` (and `allPages`, since a newly created page becomes a valid future parent option too).

## Testing

- Backend: pytest for `GET /pages/mine` — returns only the calling user's pages, excludes others', same status-computation correctness as `/pages/all`'s existing tests.
- Frontend: `pages` store test for `fetchMyPages`; component tests for `AddPageModal`/`EditPageModal` asserting the preview pane renders the current content and updates when the editor content changes (mirroring the equivalent `ReviewDetailView` tests); a new `EditorView` test asserting the Add Page button, the `myPages`-sourced row list, and Edit-button wiring, following the same test shape as `AdminPagesView.test.ts`.
- Infra: no automated test for the docker-compose file itself; manual verification is to run `docker compose up -d`, confirm MinIO is reachable on port 9000, and confirm an image upload from the RichTextEditor's "Image" button succeeds end-to-end in the browser.
