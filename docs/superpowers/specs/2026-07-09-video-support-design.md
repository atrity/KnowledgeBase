# Video Upload + Embed Support — Design

**Date**: 2026-07-09
**Status**: Approved

## Problem

The editor's Video button only accepts YouTube URLs (TipTap Youtube extension). Users
need to (a) upload video files, (b) paste direct video-file URLs, and (c) embed
YouTube/Vimeo — all rendering on public pages. The backend sanitizer's iframe host
allowlist (YouTube/Vimeo only) is a deliberate stored-XSS defense and MUST NOT be
widened; `<video>` is currently not an allowed tag at all.

## Backend

1. **Sanitizer** (`app/services/sanitize.py`):
   - Add `"video"` to `_ALLOWED_TAGS`.
   - Add `"video": {"src", "controls", "width", "height", "poster", "preload"}` to
     `_ALLOWED_ATTRIBUTES`.
   - `_TRUSTED_IFRAME_HOSTS` and the `_IframeFilter` logic are untouched.
2. **Uploads** (`app/api/uploads.py`): new `POST /uploads/video` — same dependencies as
   `/uploads/image` (auth + `require_roles("editor", "reviewer", "admin")`), but
   returns 400 `{"detail": "Only video files are accepted"}` when
   `file.content_type` doesn't start with `video/`. On success returns `{"url": ...}`
   via the existing `upload_file` service.

## Frontend

1. **`src/editor/VideoNode.ts`** — custom TipTap block node `video`:
   - attrs: `src` (required), `controls` (default true).
   - `renderHTML` → `<video controls src="…"></video>`; `parseHTML` from
     `video[src]`; atom (no editable content).
2. **`src/editor/VimeoNode.ts`** — custom TipTap block node `vimeo`:
   - attr: `src` (a `https://player.vimeo.com/video/<id>` URL).
   - `renderHTML` → `<iframe src="…" width="640" height="360" frameborder="0"
     allow="autoplay; fullscreen; picture-in-picture" allowfullscreen></iframe>`;
     `parseHTML` from `iframe[src*="player.vimeo.com"]`.
3. **RichTextEditor.vue**:
   - The ▶ Video toolbar button toggles an inline panel (below the toolbar, like the
     table controls row) containing:
     - URL text input + "Embed" button. Dispatch on the URL:
       - YouTube (`youtube.com` / `youtu.be` hosts) → existing
         `setYoutubeVideo({ src })`.
       - Vimeo (`vimeo.com/<digits>` or `player.vimeo.com/video/<digits>`) → insert
         `vimeo` node with the player URL.
       - Path ending `.mp4` / `.webm` / `.ogg` (query string ignored) → insert
         `video` node.
       - Anything else → inline error "Unsupported video URL — use YouTube, Vimeo,
         or a direct video file link (.mp4/.webm/.ogg)".
     - "Upload video…" button → file picker `accept="video/*"` → POST
       `/uploads/video` (FormData, same pattern as image upload, shares the
       uploading indicator/error display) → insert `video` node with returned URL.
   - Turndown `keep` list gains `"video"`.
4. **CSS** (`src/style.css`): `.prose video { width: 100%; border-radius: 0.5rem; }`
   so uploaded videos size to the content column on public pages and previews.

## Error handling

- Upload failure or non-video file → inline error in the editor (same element as
  image-upload errors).
- Unsupported URL → inline error in the video panel; nothing inserted.
- Sanitizer continues to strip iframes from untrusted hosts and strips event-handler
  attributes from `video` tags (nh3 default behavior).

## Testing

- Backend (`tests/test_sanitize.py` additions): `<video src controls>` survives;
  `<video onerror=...>` attribute stripped; untrusted iframe still removed.
- Backend (`tests/test_uploads_api.py` additions): `/uploads/video` accepts
  `video/mp4` (mocked `upload_file`), rejects `image/png` with 400, requires role.
- Frontend (`RichTextEditor.test.ts` additions): Vimeo URL inserts
  `player.vimeo.com` iframe HTML; `.mp4` URL inserts `<video`; unsupported URL shows
  error and inserts nothing; video file upload posts FormData to `/uploads/video`
  and inserts the returned URL.
