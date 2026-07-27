# cleanshot-direct-link

CleanShot X's Cloud uploads give you a share-*page* link
(`https://cleanshot.com/share/XXXXXXXX`), not a direct link to the image/video
itself. This is a tiny macOS background watcher that detects when such a link
lands on your clipboard and **replaces it with the direct media URL** — handy
for pasting images straight into chats, issues, or markdown.

```
https://cleanshot.com/share/XXXXXXXX
        ↓  (copied → auto-rewritten)
https://media.cleanshot.cloud/media/.../<file>.jpeg?Expires=...&Signature=...
```

## Heads up: direct URLs expire

The direct URL is a CloudFront **signed** URL that expires **~6 hours** after
it's generated. Perfect for transient pastes (Slack, Discord, a quick embed).
**Not** suitable for permanent places (READMEs, docs, wikis) — those links will
return 403 later. For anything durable, keep the original `share/` link
(re-copying it produces a fresh direct URL).

## Requirements

- macOS
- `python3` (ships with the Xcode Command Line Tools — `xcode-select --install`
  if you don't have it). Standard library only, no pip packages.

## Install

```sh
git clone https://github.com/brendandebeasi/cleanshot-direct-link.git
cd cleanshot-direct-link
./install.sh
```

That registers a per-user LaunchAgent that starts now and on every login. Copy
any `cleanshot.com/share/...` link and it's replaced automatically (you'll get a
macOS notification).

## Uninstall

```sh
./uninstall.sh
```

## One-off use (no watcher)

Resolve a single link from the command line:

```sh
python3 resolve.py https://cleanshot.com/share/XXXXXXXX
```

## How it works

- `resolve.py` — fetches the share page and pulls `media_url` (the **inline**
  signed URL) out of the `window.cleanshotCloudMedia` JSON the page embeds. No
  API key or auth. If the page format ever changes and that blob can't be
  parsed, it falls back to following `share/<slug>+`, which 302-redirects to a
  signed media URL — so a layout change degrades instead of breaking. (The
  fallback URL carries an `attachment` disposition that's part of the signature,
  so it can't be stripped to inline — hence it's a fallback, not the primary.)
- `watcher.py` — polls the clipboard; when it's *exactly* a share URL, resolves
  it and rewrites the clipboard. It never reprocesses its own output (the direct
  URL is on a different host), so there are no loops.
- `pasteboard.py` — reads the clipboard through NSPasteboard via ctypes, so the
  poll costs a sub-microsecond message send rather than a `pbpaste` subprocess
  every tick. The loop checks `changeCount` and only reads the contents when
  that moves; an idle clipboard costs nothing. No dependencies — PyObjC isn't in
  the Command Line Tools Python. Falls back to `pbpaste` if it can't load.
- `install.sh` / `uninstall.sh` — manage the LaunchAgent. The plist is generated
  at install time with the absolute path of your clone, so nothing
  machine-specific is committed.

### Why it can take a second or two

CleanShot puts the share link on your clipboard the instant the upload
*registers*, often a beat before its cloud has finished **processing** the
media. Until processing completes, the share page reports `is_processing` and
has no `media_url` yet, so the watcher retries with short backoff (typically
1–5s, 1–3 retries) until it's ready. This is server-side latency, not something
the watcher can shortcut — wait for the notification before pasting.

## Events, sound & hook

`watcher.py` fires lifecycle events — `detected`, `retrying`, `copied`,
`unchanged`, `failed` — each of which shows a macOS notification.

- **Sound:** off by default. Set `SUCCESS_SOUND` near the top of `watcher.py` to
  any aiff (e.g. `/System/Library/Sounds/Glass.aiff`) for an audible
  "safe to paste now" cue on `copied`.
- **Custom hook:** if `~/.cleanshot-hook.sh` exists and is executable, it's run
  on every event as `hook <event> <share_url> <direct_url> <detail>` — wire up a
  links history, a different sound, a menubar blip, etc. without editing the
  watcher. Example that logs every resolved link:

  ```sh
  #!/usr/bin/env bash
  # ~/.cleanshot-hook.sh  (chmod +x)
  [ "$1" = "copied" ] && printf '%s\t%s\n' "$(date -Iseconds)" "$3" >> ~/.cleanshot-links.log
  ```

## Notes

- The watcher rewrites **unconditionally**. If you actually want to share the
  CleanShot page itself (it has comments/annotations), grab that link before it
  hits the clipboard, or run `./uninstall.sh` temporarily.
- Errors are logged to `watcher.log` in the repo folder.
- Works for any media type CleanShot hosts (images and videos).

## Manage manually

```sh
# stop / start
launchctl bootout  gui/$(id -u)/com.cleanshot.directlink.watcher
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.cleanshot.directlink.watcher.plist
```
