# Public Interface Themes + Editor Preview/Markdown Modes — Design

**Date**: 2026-07-09
**Status**: Approved

## Overview

Two independent parts:

- **Part A**: Two additional public (no-login) interface designs — a Klevu-style
  (docs.klevu.com) and a SHI/Archbee-style (docs.one.shi.com) — selectable globally
  from a new admin settings page. The current design is untouched and remains the
  default.
- **Part B**: The Add/Edit page editor gets a parallel (side-by-side) live preview and
  an editable two-way markdown mode.

## Part A: Public themes + admin switch

### Backend

- New `SiteSetting` SQLModel table: `key` (str, primary key), `value` (str).
  No Alembic — picked up by `create_all()` per project convention.
- `GET /settings/site` — public, returns `{"public_theme": "classic"}` by default,
  or the stored value. Valid values: `classic`, `klevu`, `shi`.
- `PUT /settings/site` — admin-only (`require_roles("admin")`), body
  `{"public_theme": "klevu"}`; rejects values outside the three valid themes (422).
- New router `app/api/settings.py`, service-free (simple key-value get/set inline).

### Frontend theme architecture

- `src/stores/settings.ts` — Pinia store: `publicTheme` state, `fetchSiteSettings()`
  (called once from `App.vue` on mount), `updatePublicTheme(theme)` (admin save).
- `HomeView.vue` and `PageView.vue` become thin dispatchers: they resolve the active
  theme (route override via `/preview/:theme` first, else store value) and render the
  matching theme component. The existing markup moves verbatim into
  `src/themes/classic/ClassicHome.vue` and `ClassicPage.vue` — no visual change for
  the current design.
- `src/themes/klevu/KlevuHome.vue`, `KlevuPage.vue`:
  - Dark top navigation bar: brand name left, links to Home and Search right.
  - Hero: large centered heading + subline on a light background.
  - Card grid of top-level categories (icon, title, meta_description, "View articles"
    CTA) using `pagesStore.categories`.
  - Article page: same top nav, breadcrumb, prose content, rating stars (reuse the
    same rating logic/markup as classic).
- `src/themes/shi/ShiHome.vue`, `ShiPage.vue` sharing `ShiLayout.vue`:
  - `ShiLayout.vue`: header with brand + search link, fixed/sticky left sidebar
    rendering the page tree from `pagesStore.tree` — top-level categories are
    expandable/collapsible, children indented, active page highlighted; main content
    slot right.
  - `ShiHome.vue`: layout + welcome panel listing top-level categories as links.
  - `ShiPage.vue`: layout + article title, "Updated <published date>" line (formatted
    with the existing date util), prose content, rating stars, and Previous/Next links
    computed from sibling order in the tree.
- Preview routes (public): `/preview/:theme` and `/preview/:theme/pages/:slug` render
  Home/Page dispatchers with the theme forced from the route param. Invalid theme
  params fall back to `classic`.
- Theme components consume only existing store data (`fetchTree`, `fetchBySlug`,
  `categories`, `submitRating`, `fetchPublicVersionHistory` stays classic-only).

### Admin UI

- New route `/admin/settings` (`requiresRole: "admin"`) → `AdminSettingsView.vue`:
  three radio cards (Current / Klevu-style / SHI-style), each with a short description
  and a "Preview" link opening `/preview/<theme>` in a new tab; Save button calls
  `updatePublicTheme`; success/error message inline.
- Admin nav (wherever admin links are rendered, e.g. `NavBar.vue`) gains a
  "Settings" link.

## Part B: Editor parallel preview + markdown mode

- **Parallel preview**: `AddPageView.vue` and `EditPageView.vue` replace the preview
  toggle with a two-column layout on the existing `max-w-7xl` pages:
  editor left, live preview right (`grid lg:grid-cols-2`, stacking on small screens).
  The preview is the existing `prose` pane bound to `content` and updates as you type.
  `data-testid` values `edit-page-preview` / `add-page-preview` are kept; the
  `*-preview-toggle` buttons are removed.
- **Markdown mode**: `RichTextEditor.vue` gains a mode switch ("Rich text" /
  "Markdown") in the toolbar row.
  - Markdown mode replaces the WYSIWYG surface with a monospace `<textarea>`
    (same min-height) whose value is the markdown conversion of the current HTML
    (via `turndown`).
  - Typing in the textarea converts markdown → HTML (via `marked`) and emits
    `update:modelValue` (debounced ~300 ms), so the parallel preview and saves work
    identically in both modes.
  - Switching back to rich text re-renders the TipTap editor from the emitted HTML.
  - Turndown is configured to keep `iframe`, `table`, and `img` nodes as inline HTML
    (no lossy conversion); caveat: embeds/tables show as raw HTML blocks in markdown
    view.
  - New dependencies: `marked`, `turndown` (+ `@types/turndown`).

## Error handling

- `PUT /settings/site` with an unknown theme → 422; frontend shows inline error.
- Settings fetch failure on app load → silently fall back to `classic`.
- Markdown conversion errors (malformed HTML) → keep last good HTML, show inline
  error above the textarea.

## Testing

- Backend: settings endpoint tests — default value, admin write + public read-back,
  non-admin write rejected (403), invalid theme rejected (422).
- Frontend: dispatcher renders correct theme component per store value and per
  `/preview/:theme` override; ShiLayout sidebar expands/collapses categories and
  highlights the active page; KlevuHome renders a card per category; AdminSettingsView
  saves the selected theme; editor mode switch shows textarea, markdown edits emit
  converted HTML, round-trip preserves headings/bold/lists; Add/Edit views show editor
  and preview simultaneously.
