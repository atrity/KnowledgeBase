# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Status

This repo currently contains only the **backend** (`backend/`) for a Knowledge Base web app. The frontend (Vue 3 + TypeScript + Vite + Pinia + Tailwind + TipTap, per the spec) has not been created yet. Full design spec: `docs/superpowers/specs/2026-07-04-knowledge-base-design.md`. Implementation plan/task breakdown: `docs/superpowers/plans/2026-07-04-knowledge-base-implementation.md`.

## Commands

All backend commands run from `backend/`. Dependency management is **Poetry only** (no bare pip/venv workflow).

```bash
cd backend
poetry install                              # install dependencies
poetry run uvicorn app.main:app --reload    # run dev server
poetry run pytest                           # run full test suite
poetry run pytest tests/test_sanitize.py -v # run a single test file
poetry run pytest tests/test_sanitize.py::test_name -v  # run a single test
```

Tests require a real PostgreSQL database reachable via `DATABASE_URL` in `backend/.env` (see `backend/.env.example`) — there are no mocks/sqlite fallback. `tests/conftest.py` calls `init_db()` once per session (creates tables via `SQLModel.metadata.create_all`) and wraps each test in a transaction that's rolled back, so tests don't need their own cleanup.

There is no Alembic; schema changes are made directly to the SQLModel classes and picked up by `create_all()` on next `init_db()`.

## Architecture

**Layout**: `app/api/` (FastAPI routers) → `app/services/` (business logic, e.g. sanitization) / `app/core/` (auth deps, security primitives) → `app/models/` (SQLModel tables) / `app/schemas/` (Pydantic request/response bodies). `app/db.py` holds the single SQLAlchemy engine; `app/config.py` is a `pydantic-settings` `Settings` object read from `.env`, accessed via `get_settings()` (lru-cached).

**Auth**: JWT access tokens (short-lived, 15 min default) signed with `HS256`; refresh tokens are opaque random strings, stored **hashed** (SHA-256) in the `refresh_tokens` table so they're revocable server-side, delivered to the client as an httpOnly cookie. Role checks (`get_user_roles`, `require_roles` in `app/core/deps.py`) query the `user_roles`/`roles` tables on every request rather than trusting roles baked into the JWT — this means role changes take effect immediately, without waiting for token expiry. A user may hold any combination of `editor`/`reviewer`/`admin`; "viewer" is implicit (unauthenticated or no elevated role).

**Page/PageVersion split**: `Page` is the stable identity (slug, tree position via `parent_id`, tags, SEO metadata). `PageVersion` is the versioned content + workflow state (`draft` → `pending_review` → `published`/`rejected`, with `superseded` for history). Invariants enforced at the application layer (not DB constraints): at most one `published` version per page at a time, at most one active draft-lineage version (`draft`/`pending_review`/`rejected`) per page at a time. See §4 of the design spec for the full review workflow (reviewer edit+publish, admin bypass, rollback to a `superseded` version).

**HTML sanitization** (`app/services/sanitize.py`) is defense-in-depth against stored XSS, applied server-side on every write even though the frontend editor also sanitizes. It's a two-pass pipeline:
1. `_IframeFilter`, a custom `HTMLParser` subclass, walks the raw HTML and strips any `<iframe>` whose `src` host isn't in the allowlist (YouTube/Vimeo). This runs *before* `nh3.clean` because a general-purpose sanitizer alone can't do host-based filtering, and because naive regex/substring approaches on iframe host matching are bypassable (decoy query-string hosts, nested iframes, unclosed tags, self-closing `<iframe/>` syntax that real browsers don't treat as self-closing). Read the class docstring/comments in that file before touching iframe handling — this logic has already been hardened against several bypasses (see git history for `fix: suppress self-closing iframe tags` and `fix: use stack-based iframe suppression`).
2. `nh3.clean()` (Rust-backed HTML sanitizer) enforces the final tag/attribute allowlist.

**Search**: uses PostgreSQL native full-text search (`to_tsvector`/`plainto_tsquery` via raw `text()` SQL in `app/api/pages.py`), not an external search engine — this is an explicit v1 scope decision. Zero-result searches are logged to `failed_search_queries` for admin visibility into missing content.

**Analytics tables** (`app/models/analytics.py`): `PageViewEvent` (incremented inline inside `GET /pages/{slug}`, not a separate endpoint — avoids an extra round trip), `Rating` (anonymous, keyed by session id, one per session per page), `FailedSearchQuery`.
