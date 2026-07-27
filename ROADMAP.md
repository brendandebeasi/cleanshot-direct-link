# Roadmap — active backlog

Open work only. Finished items are cut from this file and pasted into
`docs/plans/ROADMAP-DONE.md` under the date they landed.

Item shape: stable ID, checkbox, and a meta line with `pri:` (P0-P3),
`status:` (todo | wip | blocked | done), and optional `ev:` (file:line).

## 2026-07-26

- [ ] **PERF-02** — Rotate or cap `watcher.log`
  - pri: P3 · status: todo · ev: install.sh:33
  - The LaunchAgent appends stdout/stderr forever with no rotation. Harmless
    today (30KB in 14 days) but unbounded.

- [ ] **FEAT-01** — Handle share URLs arriving with surrounding whitespace or markdown
  - pri: P3 · status: todo · ev: resolve.py:23
  - `SHARE_RE` anchors on the whole string, so a URL pasted inside markdown
    link syntax or with a trailing period is ignored.

- [ ] **TEST-01** — Add a test harness
  - pri: P2 · status: todo
  - Detection, rewrite, resolve-failure, and the pbpaste fallback were all
    verified by hand. Worth pinning down so the next change to the poll loop
    can't silently regress them.
