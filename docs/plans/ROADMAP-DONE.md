# Roadmap — completed

Items are cut whole from `ROADMAP.md` once verified and pasted here under the
date they landed, newest first.

## 2026-07-26

- [x] **PERF-01** — Stop forking `pbpaste` on every clipboard poll
  - pri: P1 · status: done · ev: watcher.py:161
  - done: 2026-07-26 — Poll `NSPasteboard.changeCount` through a ctypes shim
    and only read the contents when it moves. The old loop spawned a process
    every 0.3s, about 285,000 a day, costing over 1% of a core continuously
    with an idle clipboard. PyObjC isn't available in the Command Line Tools
    Python, hence ctypes; `pbpaste` stays as a fallback if the native path
    can't load.
