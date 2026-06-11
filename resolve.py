#!/usr/bin/env python3
"""Resolve a cleanshot.com/share/<slug> URL to its direct signed media URL.

The share page embeds the full media object in a `window.cleanshotCloudMedia`
JSON blob; `media_url` is the inline-viewable, full-resolution (signed) URL.
Note: that URL is a CloudFront signed URL and expires ~6h after the page fetch.

Primary path is scraping that blob, because `media_url` is the *inline* URL
(renders in chats/markdown). As a resilience fallback — if the page format
changes and the blob can't be parsed — we follow the `share/<slug>+` link,
which 302-redirects straight to a signed media URL. That fallback URL carries a
`response-content-disposition=attachment` policy (forces download instead of
inline render), and the disposition is part of the signature so it can't be
stripped — hence it's a fallback, not the primary.
"""
import json
import re
import socket
import sys
import time
import urllib.request

SHARE_RE = re.compile(r"^https?://cleanshot\.com/share/[\w-]+/?$")
_BLOB_RE = re.compile(r"window\.cleanshotCloudMedia=JSON\.parse\('(.*?)'\)", re.S)

# Tight timeout so a hung request fails fast and we can retry, instead of
# silently blocking the caller for many seconds.
TIMEOUT = 4
MAX_ATTEMPTS = 6
# Backoff between attempts (seconds); index = attempt that just failed - 1.
_BACKOFF = [0.5, 1.0, 1.5, 2.0, 3.0]

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def is_share_url(text):
    return bool(SHARE_RE.match(text.strip()))


def _fetch_media(share_url, timeout=TIMEOUT):
    """Fetch the share page and return the parsed media dict."""
    req = urllib.request.Request(share_url, headers=_HEADERS)
    html = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")
    m = _BLOB_RE.search(html)
    if not m:
        raise ValueError("cleanshotCloudMedia blob not found in page")
    # The blob is a JS string literal whose escapes (\uXXXX, \\, \/) are also
    # valid JSON string escapes, so decode it as a JSON string, then parse.
    js_text = json.loads('"' + m.group(1).replace('"', '\\"') + '"')
    return json.loads(js_text)


class _CaptureRedirect(urllib.request.HTTPRedirectHandler):
    """Stop urllib from following the redirect; surface the target instead.

    Lets us read the 302 Location of `share/<slug>+` without downloading the
    (potentially large) media body it points at.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise _Redirected(newurl)


class _Redirected(Exception):
    def __init__(self, location):
        self.location = location


def _resolve_via_redirect(share_url, timeout=TIMEOUT):
    """Fallback: follow `share/<slug>+`, which 302s to a signed media URL.

    Returns the (attachment-disposition) direct URL, or None if the link
    doesn't redirect yet (still processing). Used only when the page blob
    can't be parsed, so a CleanShot page-format change doesn't break us.
    """
    plus = share_url.rstrip("/") + "+"
    opener = urllib.request.build_opener(_CaptureRedirect)
    try:
        opener.open(urllib.request.Request(plus, headers=_HEADERS), timeout=timeout)
    except _Redirected as r:
        return r.location
    return None


def resolve(share_url, on_retry=None):
    """Return the direct media_url for a share URL. Raises on failure.

    Retries on any error (network, missing blob, upload-in-progress) with
    short backoff so transient failures don't surface to the user. The
    optional `on_retry(attempt, max_attempts, reason)` callback fires
    between attempts so callers can show progress.
    """
    last_err = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            media = _fetch_media(share_url)
            url = media.get("media_url")
            if url:
                return url
            if media.get("is_uploading") or media.get("is_processing"):
                last_err = "still uploading/processing"
            else:
                last_err = "media_url missing (expired or non-media share?)"
        except urllib.error.HTTPError as e:
            # 4xx other than 429 won't fix itself; surface immediately.
            if 400 <= e.code < 500 and e.code != 429:
                raise RuntimeError("HTTP %d: %s" % (e.code, e.reason))
            last_err = "HTTP %d: %s" % (e.code, e.reason)
        except ValueError as e:
            # Blob missing/unparseable -> likely a page-format change, not a
            # transient blip. Try the `+` redirect before retrying the scrape;
            # it yields the attachment-disposition URL (still a valid direct
            # link), so we degrade gracefully instead of failing outright.
            last_err = "%s: %s" % (type(e).__name__, e)
            try:
                fallback = _resolve_via_redirect(share_url)
                if fallback:
                    return fallback
            except Exception as fe:  # noqa: BLE001
                last_err = "blob parse failed (%s); redirect fallback: %s" % (e, fe)
        except (socket.timeout, urllib.error.URLError) as e:
            last_err = "%s: %s" % (type(e).__name__, e)
        if attempt < MAX_ATTEMPTS:
            if on_retry:
                try:
                    on_retry(attempt, MAX_ATTEMPTS, last_err)
                except Exception:
                    pass
            time.sleep(_BACKOFF[min(attempt - 1, len(_BACKOFF) - 1)])
    raise RuntimeError("failed after %d attempts: %s" % (MAX_ATTEMPTS, last_err))


def main(argv):
    if len(argv) != 2:
        print("usage: resolve.py <cleanshot-share-url>", file=sys.stderr)
        return 2
    arg = argv[1].strip()
    if not is_share_url(arg):
        print("not a cleanshot.com/share URL: %s" % arg, file=sys.stderr)
        return 2
    try:
        print(resolve(arg, on_retry=lambda a, m, e: print(
            "attempt %d/%d failed (%s), retrying..." % (a, m, e), file=sys.stderr)))
    except Exception as e:  # noqa: BLE001 - surface any failure to the caller
        print("error: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
