#!/usr/bin/env python3
"""Resolve a cleanshot.com/share/<slug> URL to its direct signed media URL.

The share page embeds the full media object in a `window.cleanshotCloudMedia`
JSON blob; `media_url` is the inline-viewable, full-resolution (signed) URL.
Note: that URL is a CloudFront signed URL and expires ~6h after the page fetch.
"""
import json
import re
import sys
import time
import urllib.request

SHARE_RE = re.compile(r"^https?://cleanshot\.com/share/[\w-]+/?$")
_BLOB_RE = re.compile(r"window\.cleanshotCloudMedia=JSON\.parse\('(.*?)'\)", re.S)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def is_share_url(text):
    return bool(SHARE_RE.match(text.strip()))


def _fetch_media(share_url, timeout=15):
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


def resolve(share_url, timeout=15, retries=5, retry_delay=2):
    """Return the direct media_url for a share URL. Raises on failure."""
    for attempt in range(retries):
        media = _fetch_media(share_url, timeout=timeout)
        url = media.get("media_url")
        if url:
            return url
        # Media is still uploading/processing — wait and retry.
        if media.get("is_uploading") or media.get("is_processing"):
            if attempt < retries - 1:
                time.sleep(retry_delay)
                continue
        raise ValueError("media_url missing (expired or non-media share?)")
    raise ValueError("media_url not available after %d retries" % retries)


def main(argv):
    if len(argv) != 2:
        print("usage: resolve.py <cleanshot-share-url>", file=sys.stderr)
        return 2
    arg = argv[1].strip()
    if not is_share_url(arg):
        print("not a cleanshot.com/share URL: %s" % arg, file=sys.stderr)
        return 2
    try:
        print(resolve(arg))
    except Exception as e:  # noqa: BLE001 - surface any failure to the caller
        print("error: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
