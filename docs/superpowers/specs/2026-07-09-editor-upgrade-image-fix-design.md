# Editor Upgrade + Image Upload Fix — Design

**Date**: 2026-07-09
**Status**: Approved

## Problem

1. Images uploaded from the admin page editor render broken. Root cause: uploads to the
   remote MinIO (`https://fileshare.profit365.in`, bucket `knowledge-base-uploads`)
   succeed, but the bucket has no anonymous-download policy, so fetching the returned
   URL yields **403 Forbidden**. (The local docker-compose init runs
   `mc anonymous set download`; the remote bucket never got the equivalent policy.)
2. The TipTap editor is bare-bones (B, I, Image, Video, Table buttons only), small
   (`min-h-[200px]`), and on `EditPageView` it is squeezed into half of a `max-w-4xl`
   column beside an always-on preview pane.

## Part 1: Bucket policy fix (no code change)

Apply a public-read (`s3:GetObject`) bucket policy to `knowledge-base-uploads` on the
remote MinIO via `boto3.put_bucket_policy`, using the credentials already in
`backend/.env`. This mirrors the intended design in `docker-compose.yml`
(`mc anonymous set download`). Existing broken images start working immediately.
Object keys are UUID-prefixed, so URLs are unguessable.

Rejected alternatives: presigned URLs (expire — breaks images embedded in published
HTML); backend proxy endpoint (extra latency/endpoint for content that is public
knowledge-base material anyway).

## Part 2: RichTextEditor.vue rework (in place, no new dependencies)

All required TipTap extensions are already installed.

- **Toolbar** (grouped, with active-state highlighting via `editor.isActive(...)`):
  - Blocks: Paragraph, H1, H2, H3
  - Marks: Bold, Italic, Strike
  - Lists/blocks: bullet list, ordered list, blockquote, code block, horizontal rule
  - History: undo, redo
  - **Image**: file picker → POST `/uploads/image` → `setImage({ src })`. Shows an
    uploading indicator and an inline error message on failure (currently failures are
    silently swallowed).
  - **Video**: URL prompt → `setYoutubeVideo`.
  - **Table**: insert 3×3 with header row; contextual controls (add/delete row/column,
    delete table) shown only when the cursor is inside a table.
- **Size/typography**: editing surface `min-h-[500px]`, scrollable, `prose max-w-none`
  styling so headings/tables/images render correctly while editing.

## Part 3: Edit/Add page layout

- `EditPageView.vue` and `AddPageView.vue` widen to `max-w-7xl`.
- Metadata fields (title, slug, parent, SEO) in a compact section on top; editor
  full-width below.
- The always-on side preview is replaced by a **Preview toggle**: a button swaps the
  editor for a rendered `prose` preview pane of the same size.

## Testing

- Update `RichTextEditor.test.ts` for the new toolbar (buttons render, image upload
  posts FormData and inserts the returned URL, upload failure shows the error).
- Update `EditPageView`/`AddPageView` tests for the preview toggle.
- Manual end-to-end: `/admin/pages/99/edit` — upload a real image, insert a table and a
  YouTube video, save draft, verify rendering on the public page.

## Error handling

- Image upload failure → inline error in the toolbar area, editor content untouched.
- Bucket policy application is verified by re-fetching an uploaded object (expect 200).
