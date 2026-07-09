# Admin-Configurable Trusted Embed Hosts — Design

**Date**: 2026-07-09
**Status**: Approved

## Problem

Embed URLs from providers like ScribeHow serve HTML pages, so they need `<iframe>`
embedding — but the sanitizer's iframe allowlist is hardcoded to YouTube/Vimeo.
Admins need a portal option to trust additional embed hosts.

## Backend

1. **Storage**: reuse `site_settings`; new key `trusted_iframe_hosts`, value = JSON
   array of hostnames (e.g. `["scribehow.com"]`).
2. **API** (`app/api/settings.py`):
   - `GET /settings/site` (public) now returns
     `{"public_theme": ..., "trusted_iframe_hosts": [...]}`.
   - `PUT /settings/site` (admin-only): `public_theme` and `trusted_iframe_hosts`
     both become optional; only provided fields are updated. Each host must match a
     bare-hostname regex (`name.tld`, letters/digits/hyphens/dots — no scheme, no
     slashes); otherwise 422 `{"detail": "Invalid hostname: <value>"}`. Duplicates
     de-duplicated, hosts lowercased.
3. **Sanitizer** (`app/services/sanitize.py`): `sanitize_html(raw_html,
   extra_iframe_hosts=())` — extra hosts union with the built-in
   `_TRUSTED_IFRAME_HOSTS` using the existing exact-or-subdomain matching.
   `_IframeFilter` internals unchanged; YouTube/Vimeo are always trusted and cannot
   be removed.
4. **Callers** (`app/api/pages.py` and any other `sanitize_html` call sites that
   sanitize page content): load the setting from the DB in the same session and pass
   it as `extra_iframe_hosts`.

## Frontend

1. **Settings store**: `trustedIframeHosts: string[]` state (default `[]`), filled by
   `fetchSiteSettings()`; new action `updateTrustedIframeHosts(hosts: string[])` →
   `PUT /settings/site {trusted_iframe_hosts}` and updates state.
2. **Admin portal** (`AdminSettingsView.vue`): new "Trusted embed hosts" section:
   - Fixed badges for built-ins: `youtube.com`, `vimeo.com` (not removable).
   - List of admin-added hosts, each with a Remove button.
   - Input + Add button (client-side hostname check, lowercased, de-duplicated).
   - Its own Save button + saved/error message.
3. **Editor** (`RichTextEditor.vue` + new `src/editor/EmbedNode.ts`):
   - New generic TipTap node `iframeEmbed`: attr `src`; renders
     `<iframe src width="100%" height="480" frameborder="0" allowfullscreen>`;
     parses `iframe:not([src*="youtube.com"]):not([src*="youtube-nocookie.com"]):not([src*="player.vimeo.com"])`
     so YouTube/Vimeo keep their dedicated nodes.
   - `embedVideo()` dispatch order: YouTube → Vimeo → host matches
     `settingsStore.trustedIframeHosts` (exact or subdomain) → `setIframeEmbed`;
     otherwise `<video>` tag (unchanged fallback).
   - The editor reads hosts from the settings store (already fetched on app load).

## Error handling

- PUT with a non-hostname entry → 422; admin UI shows the message inline.
- Iframes from hosts an admin later removes are stripped on the next save of that
  page (sanitizer no longer trusts them); already-published HTML is unaffected until
  re-published.

## Testing

- Backend settings: hosts round-trip; invalid hostname 422; theme-only update leaves
  hosts untouched; non-admin 403.
- Backend sanitizer: iframe from extra host survives with
  `extra_iframe_hosts=["scribehow.com"]` (including subdomains); same iframe
  stripped without extras; YouTube still trusted alongside extras.
- Frontend: admin section renders hosts, add/remove works, save calls the store;
  editor embeds iframe for a trusted host and video tag for an unknown host.
