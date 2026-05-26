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

- `resolve.py` — fetches the share page and pulls `media_url` out of the
  `window.cleanshotCloudMedia` JSON the page embeds. No API key or auth.
- `watcher.py` — polls the clipboard; when it's *exactly* a share URL, resolves
  it and rewrites the clipboard. It never reprocesses its own output (the direct
  URL is on a different host), so there are no loops.
- `install.sh` / `uninstall.sh` — manage the LaunchAgent. The plist is generated
  at install time with the absolute path of your clone, so nothing
  machine-specific is committed.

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
