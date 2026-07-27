#!/usr/bin/env python3
"""Background clipboard watcher: rewrites cleanshot.com/share URLs to direct ones.

Polls the macOS clipboard; whenever its contents are *exactly* a
cleanshot.com/share/<slug> URL, dispatches a worker thread that resolves it
to the direct signed media URL and replaces the clipboard with that URL.

The poll checks NSPasteboard's `changeCount` (see pasteboard.py), which costs
under a microsecond, and only reads the contents when that counter moves. The
older approach of shelling out to `pbpaste` every tick spawned ~285,000
processes a day and burned over 1% of a core around the clock for a clipboard
nobody was touching.

The resolve runs in a worker thread so the poller stays responsive — copying
a second share URL while the first is still being resolved doesn't get
dropped. The worker only overwrites the clipboard if the original share URL
is still there, so a fresh copy by the user isn't clobbered.
"""
import logging
import os
import subprocess
import sys
import threading
import time

logging.basicConfig(
    format="%(asctime)s %(levelname)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pasteboard  # noqa: E402
from resolve import is_share_url, resolve  # noqa: E402

POLL_SECONDS = 0.3

# Optional sound on a successful rewrite. Disabled — the notification banner is
# the "safe to paste now" signal. To re-enable an audible cue, set this to any
# aiff under /System/Library/Sounds, e.g. "/System/Library/Sounds/Glass.aiff".
SUCCESS_SOUND = None

# Optional user hook: if this file exists and is executable, it's run on every
# lifecycle event as `hook <event> <share_url> <direct_url> <detail>`, where
# event is one of: detected, retrying, copied, unchanged, failed. Lets you wire
# the watcher to anything (logging, a different sound, a menubar blip) without
# touching this file.
HOOK_PATH = os.path.expanduser("~/.cleanshot-hook.sh")

_state_lock = threading.Lock()
_in_flight = set()


def pbpaste():
    """Read the clipboard, preferring the native path over a subprocess."""
    if pasteboard.available():
        return pasteboard.read_text()
    try:
        return subprocess.run(
            ["pbpaste"], capture_output=True, text=True, timeout=5
        ).stdout
    except Exception:
        return ""


def pbcopy(text):
    subprocess.run(["pbcopy"], input=text, text=True, timeout=5)


def notify(message):
    msg = message.replace('"', "'")
    subprocess.run(
        ["osascript", "-e",
         'display notification "%s" with title "CleanShot Direct Link"' % msg],
        timeout=5,
    )


def _play(sound):
    # Fire-and-forget; never block the worker on audio.
    try:
        subprocess.Popen(
            ["afplay", sound],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception:  # noqa: BLE001
        pass


def _run_hook(event, share_url, direct, detail):
    if not (os.path.isfile(HOOK_PATH) and os.access(HOOK_PATH, os.X_OK)):
        return
    try:
        subprocess.Popen(
            [HOOK_PATH, event, share_url or "", direct or "", detail or ""],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception as e:  # noqa: BLE001
        log.warning("hook %s failed: %s", event, e)


def emit(event, share_url="", direct="", detail=""):
    """Fire a lifecycle event: notify + (on success) sound + user hook.

    event is one of: detected, retrying, copied, unchanged, failed.
    """
    msg = {
        "detected": "Resolving share link...",
        "copied": "Replaced share link with direct image URL",
        "unchanged": "Resolved, but clipboard changed - not overwritten",
    }.get(event)
    if event == "failed":
        msg = "Could not resolve: %s" % ((detail or "unknown error")[:120])
    elif event == "retrying":
        msg = detail
    if msg:
        notify(msg)
    if event == "copied" and SUCCESS_SOUND:
        _play(SUCCESS_SOUND)
    _run_hook(event, share_url, direct, detail)


def _handle(share_url):
    def on_retry(attempt, max_attempts, reason):
        log.info("retry %d/%d: %s", attempt, max_attempts, reason)
        # Only notify from the second retry onward — the first failure is
        # usually a transient blip that resolves silently within a second.
        if attempt >= 2:
            emit("retrying", share_url,
                 detail="Still resolving (attempt %d/%d)..." % (attempt + 1, max_attempts))

    try:
        emit("detected", share_url)
        direct = resolve(share_url, on_retry=on_retry)
        # Only overwrite if the user hasn't copied something else in the
        # meantime — otherwise we'd clobber a fresh selection.
        current = pbpaste().strip()
        if current == share_url:
            pbcopy(direct)
            log.info("resolved %s -> %s", share_url, direct[:80])
            emit("copied", share_url, direct)
        else:
            log.info("resolved %s but clipboard moved on; not overwriting", share_url)
            emit("unchanged", share_url, direct)
    except Exception as e:  # noqa: BLE001
        log.error("resolve failed for %s: %s", share_url, e)
        emit("failed", share_url, detail=str(e))
    finally:
        with _state_lock:
            _in_flight.discard(share_url)


def _dispatch(text):
    """Start a resolve for `text` if it's a share URL we aren't already on."""
    stripped = text.strip()
    if not is_share_url(stripped):
        return
    with _state_lock:
        already = stripped in _in_flight
        if not already:
            _in_flight.add(stripped)
    if already:
        return
    log.info("detected share URL: %s", stripped)
    threading.Thread(target=_handle, args=(stripped,), daemon=True).start()


def main():
    native = pasteboard.available()
    log.info("watcher started (clipboard reads: %s)",
             "native changeCount" if native else "pbpaste fallback")
    last_count = None
    last_text = None
    while True:
        # On the native path the counter only moves when something writes to
        # the pasteboard, so an idle clipboard never costs a read. Without it
        # there's nothing to compare but the contents themselves, which means
        # one pbpaste per tick, as before.
        if native:
            count = pasteboard.change_count()
            changed = count != last_count
            last_count = count
        else:
            changed = True

        if changed:
            cur = pbpaste()
            if cur != last_text:
                last_text = cur
                _dispatch(cur)

        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
