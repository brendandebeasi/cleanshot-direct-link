# Changelog

Newest first. Behavior, not code — no file paths or function names.

## [Unreleased]

### 2026-07-26 — Clipboard polling no longer burns CPU

- Watcher polls the pasteboard change counter instead of running `pbpaste`. — bd
- Idle CPU use drops from roughly 1.4% of a core to near zero. — bd
- Falls back to `pbpaste` automatically if the native path can't load. — bd
