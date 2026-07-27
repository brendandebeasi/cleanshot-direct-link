#!/usr/bin/env python3
"""Native macOS pasteboard reads, without forking a process per poll.

The watcher previously called `pbpaste` on every tick. At a 0.3s interval that
is ~3.3 fork+execs a second, roughly 285,000 process spawns a day, and it cost
about 1.4% of a core continuously even with an idle clipboard.

NSPasteboard exposes `changeCount`, an integer that only advances when
something writes to the pasteboard. Reading it is a single Objective-C message
send (~2 microseconds), so the poll loop can run at the same interval for
effectively no cost and only touch the actual contents when they change.

PyObjC ships with neither the Command Line Tools nor the system Python 3.9, and
this repo deliberately has no dependencies, so the bridge here is ctypes over
libobjc rather than `import AppKit`. If any of that fails to load — a future OS
moving the framework, a stripped-down environment — `available()` returns False
and the caller falls back to pbpaste.
"""
import ctypes
import ctypes.util

__all__ = ["available", "change_count", "read_text"]

_ready = False

try:
    _objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    _appkit = ctypes.cdll.LoadLibrary(
        "/System/Library/Frameworks/AppKit.framework/AppKit"
    )

    _objc.objc_getClass.restype = ctypes.c_void_p
    _objc.objc_getClass.argtypes = [ctypes.c_char_p]
    _objc.sel_registerName.restype = ctypes.c_void_p
    _objc.sel_registerName.argtypes = [ctypes.c_char_p]

    def _sel(name):
        return ctypes.c_void_p(_objc.sel_registerName(name))

    # objc_msgSend is variadic in C; ctypes needs one concrete prototype per
    # call signature, built once here rather than per call.
    def _send(restype, *argtypes):
        return ctypes.CFUNCTYPE(
            restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes
        )(ctypes.cast(_objc.objc_msgSend, ctypes.c_void_p).value)

    _msg_id = _send(ctypes.c_void_p)
    _msg_int = _send(ctypes.c_longlong)
    _msg_str = _send(ctypes.c_char_p)
    _msg_id_arg = _send(ctypes.c_void_p, ctypes.c_void_p)
    _msg_void = _send(None)

    _SEL_GENERAL = _sel(b"generalPasteboard")
    _SEL_CHANGE_COUNT = _sel(b"changeCount")
    _SEL_STRING_FOR_TYPE = _sel(b"stringForType:")
    _SEL_UTF8 = _sel(b"UTF8String")
    _SEL_ALLOC = _sel(b"alloc")
    _SEL_INIT = _sel(b"init")
    _SEL_DRAIN = _sel(b"drain")

    _NSAutoreleasePool = ctypes.c_void_p(_objc.objc_getClass(b"NSAutoreleasePool"))
    _pasteboard = ctypes.c_void_p(
        _msg_id(ctypes.c_void_p(_objc.objc_getClass(b"NSPasteboard")), _SEL_GENERAL)
    )
    # public.utf8-plain-text, as an NSString* global in AppKit.
    _TYPE_STRING = ctypes.c_void_p.in_dll(_appkit, "NSPasteboardTypeString")

    if _pasteboard.value:
        _ready = True
except Exception:  # noqa: BLE001 - any failure here just means "use pbpaste"
    _ready = False


def available():
    """True if the native path loaded and can be used."""
    return _ready


def change_count():
    """Monotonic counter that advances on every write to the pasteboard.

    Cheap enough to call in a tight poll loop. Returns -1 if unavailable, which
    never equals a real change count, so callers treat it as "always changed".
    """
    if not _ready:
        return -1
    return _msg_int(_pasteboard, _SEL_CHANGE_COUNT)


def read_text():
    """Current pasteboard contents as text, or "" if it holds no plain text.

    Each call gets its own autorelease pool so it is safe to call from any
    thread without leaking the autoreleased NSString.
    """
    if not _ready:
        return ""
    pool = _msg_id(_NSAutoreleasePool, _SEL_ALLOC)
    pool = _msg_id(ctypes.c_void_p(pool), _SEL_INIT)
    try:
        s = _msg_id_arg(_pasteboard, _SEL_STRING_FOR_TYPE, _TYPE_STRING)
        if not s:
            return ""
        raw = _msg_str(ctypes.c_void_p(s), _SEL_UTF8)
        return raw.decode("utf-8", "replace") if raw else ""
    finally:
        _msg_void(ctypes.c_void_p(pool), _SEL_DRAIN)
