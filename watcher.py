#!/usr/bin/env python3
"""Background clipboard watcher: rewrites cleanshot.com/share URLs to direct ones.

Polls the macOS clipboard; whenever its contents are *exactly* a
cleanshot.com/share/<slug> URL, resolves it to the direct signed media URL and
replaces the clipboard with that URL. Loop-guarded so it never reprocesses the
URL it just wrote (the direct URL is on a different host and won't re-match).
"""
import logging
import os
import subprocess
import sys
import time

logging.basicConfig(
    format="%(asctime)s %(levelname)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve import is_share_url, resolve  # noqa: E402

POLL_SECONDS = 0.7


def pbpaste():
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


def main():
    log.info("watcher started")
    last = None
    while True:
        cur = pbpaste()
        if cur != last:
            last = cur  # mark seen up front so failures don't spam-retry
            if is_share_url(cur):
                log.info("detected share URL: %s", cur.strip())
                try:
                    direct = resolve(cur.strip())
                    pbcopy(direct)
                    last = direct  # avoid reprocessing our own write
                    log.info("resolved to: %s", direct[:80])
                    notify("Replaced share link with direct image URL")
                except Exception as e:  # noqa: BLE001
                    import traceback
                    log.error("resolve failed: %s\n%s", e, traceback.format_exc())
                    notify("Could not resolve: %s" % str(e)[:80])
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
