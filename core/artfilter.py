"""Derived grey-scale pictures for graphics mods (monochrome design, block 2).

HD EXTENSION `graphics_mods`. A graphics mod's `mod.json` may say

    "derive": {"greyscale": ["assets/shared/backgrounds/*.png", ...]}

(globs on tree paths: `*` stays inside one folder, `**` crosses folders).
For such a path `Resources.resolve` answers a grey PNG made from the
picture that would have won (the mod's, else the default's or the base
pack's) instead of the picture itself. The original file is never
written: the grey picture lives in `<user_dir>/cache/derived/`, named by
a hash of path + size + mtime + rule version, so it is computed once and
a changed source makes a new name.

The grey is the weighted luma (Rec.709 weights 0.2126/0.7152/0.0722) of
the stored values, NOT linearised and NOT darkened: white stays white,
the picture keeps its brightness and detail. Alpha is copied unchanged;
the result is 8-bit RGBA.

Without a rule `active()` is one dict lookup and nothing here touches the
disk (the default design is unchanged). A source that cannot be read or
a cache that cannot be written gives the ORIGINAL back with one log line,
never a crash.

Loaders that build paths from `Resources.roots()` are served by a mirror
root (`mirror_root()`): a folder shaped like the tree whose entries are
links to the derived files, built once per rule set. `resolve_dir`
gets the same for a whole directory (banner, skin) through `derived_dir`.
"""
import glob
import hashlib
import logging
import os
import re
import shutil
import threading

import numpy as np

from core import usermod

log = logging.getLogger("artfilter")

#: Bump when the grey formula or the file format changes: it is part of
#: every cache name, so old derived files are simply never asked for.
RULE_VERSION = 3   # 2: PNG text chunks carried over; 3: tint regions as written

#: Integer Rec.709 weights (sum 10000: white stays 255 exactly).
_WR, _WG, _WB = 2126, 7152, 722

_state = {"key": None, "globs": (), "regex": (), "sig": "", "keep": (),
          "mirror": None, "dirs": {}, "dirs_fresh": False}
#: The keep_colour object the compiled rules were made from (identity).
_last_keep = [None]
_warned = set()
#: Sources whose derivation failed: not tried again at every `resolve` (a
#: 4K picture re-read and re-converted per call would cost hundreds of ms).
_failed = set()


def _warn_once(key, msg, *args):
    if key not in _warned:
        _warned.add(key)
        log.warning(msg, *args)


# ── Rules ────────────────────────────────────────────────

def _meta():
    return getattr(usermod, "meta", lambda: {})() or {}


def _glob_regex(pattern):
    out, i = [], 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
            continue
        out.append("[^/]*" if c == "*" else "[^/]" if c == "?"
                   else re.escape(c))
        i += 1
    return re.compile("".join(out) + r"\Z")


#: What a mod's rule list may hold. A glob is a regex underneath, and
#: `*a*a*a*a*a*a*a*a*b` backtracks for minutes on a path that does not match
#: (measured: n=8 stars 0.8 s, n=12 never returned); `..` would build the
#: mirror outside its folder. Both are refused, once, in the log.
MAX_GLOBS = 64
MAX_GLOB_LEN = 200
MAX_STARS = 4


def _usable(g):
    if len(g) > MAX_GLOB_LEN:
        return "longer than %d characters" % MAX_GLOB_LEN
    if ".." in g.split("/"):
        return "a '..' folder"
    if "\x00" in g:
        return "a NUL character"
    if g.replace("**", "*").count("*") > MAX_STARS:
        return "more than %d wildcards" % MAX_STARS
    return None


def _parse_keep(raw):
    """`derive.keep_colour` -> ((glob, regex, bands), ...). A band is
    (hue_lo, hue_hi, sat_min, val_min, strength) with the hue in degrees;
    a malformed entry is skipped with one log line."""
    out = []
    if not isinstance(raw, dict):
        return ()
    for g, bands in list(raw.items())[:MAX_GLOBS]:
        if not isinstance(g, str) or not isinstance(bands, list) \
                or _usable(g.lstrip("/")):
            _warn_once("keep:%s" % (g,), "artfilter: keep_colour rule %r "
                       "ignored", str(g)[:60])
            continue
        good = []
        for b in bands[:16]:
            try:
                if isinstance(b, dict) and "gamma" in b:
                    # a tone entry, not a band: lifts the grey's shadows
                    good.append(("gamma", min(2.0, max(0.4,
                                                       float(b["gamma"])))))
                    continue
                if isinstance(b, dict) and "tint" in b:
                    # warm lights: the bright pixels inside a region (shares
                    # of the picture) mix toward a tint colour
                    x0, y0, x1, y1 = (min(1.0, max(0.0, float(v)))
                                      for v in b["region"])
                    good.append(("tint", x0, y0, x1, y1,
                                 min(1.0, max(0.0, float(b.get("bright",
                                                               0.8)))),
                                 tuple(int(c) & 255 for c in b["tint"][:3]),
                                 min(1.0, max(0.0, float(b.get("strength",
                                                               0.7))))))
                    continue
                lo, hi = (float(v) for v in b["hue"])
                good.append((lo % 360.0, hi % 360.0,
                             min(1.0, max(0.0, float(b.get("sat", 0.3)))),
                             min(1.0, max(0.0, float(b.get("val", 0.2)))),
                             min(1.0, max(0.0, float(b.get("strength", 1.0))))))
            except Exception:
                _warn_once("keepb:%s" % (b,), "artfilter: a keep_colour "
                           "band in %r is malformed, skipped", g[:60])
        if good:
            g = g.replace("\\", "/").lstrip("/")
            out.append((g, _glob_regex(g), tuple(good)))
    return tuple(out)


def keep_for(relpath):
    """The colour bands kept in the grey picture of this tree path."""
    rel = relpath.replace("\\", "/")
    bands = ()
    for _g, rx, b in _state["keep"]:
        if rx.match(rel):
            bands += b
    return bands


def _band_weight(rgb, bands):
    """0..1 per pixel: how much of its own colour a pixel keeps. Soft
    edges (smoothstep) in hue, saturation and value, so a kept glow has no
    hard rim."""
    f = rgb.astype(np.float32) / 255.0
    mx, mn = f.max(-1), f.min(-1)
    d = mx - mn
    sat = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0.0)
    safe = np.maximum(d, 1e-6)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    h = np.where(mx == r, ((g - b) / safe) % 6.0,
                 np.where(mx == g, (b - r) / safe + 2.0, (r - g) / safe + 4.0))
    h = h * 60.0
    w = np.zeros(h.shape, np.float32)

    def ss(x, a, b_):
        t = np.clip((x - a) / max(b_ - a, 1e-6), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)
    for lo, hi, smin, vmin, strength in bands:
        span = (hi - lo) % 360.0 or 360.0
        off = (h - lo) % 360.0
        edge = 8.0
        hw = ss(off, 0.0, edge) * (1.0 - ss(off, span - edge, span))
        hw = np.where(off <= span, hw, 0.0)
        bw = hw * ss(sat, smin * 0.7, smin * 1.3 + 1e-3) \
            * ss(mx, vmin * 0.7, vmin * 1.3 + 1e-3) * strength
        w = np.maximum(w, bw)
    return w


def active():
    """The active grey-scale globs as a tuple, `()` for none. Cheap: the
    compiled form is kept until the rule list object changes."""
    try:
        m = _meta()
        d = m.get("derive") if isinstance(m, dict) else None
        raw = d.get("greyscale") if isinstance(d, dict) else None
        rawkeep = d.get("keep_colour") if isinstance(d, dict) else None
    except Exception:                                    # never a crash
        raw = rawkeep = None
    if _state["key"] is not raw or _last_keep[0] is not rawkeep:
        globs = []
        for g in (raw[:MAX_GLOBS] if isinstance(raw, (list, tuple)) else ()):
            if not isinstance(g, str) or not g:
                continue
            g = g.replace("\\", "/").lstrip("/")
            why = _usable(g)
            if why:
                _warn_once("glob:" + g, "artfilter: derive rule %r ignored "
                           "(%s)", g[:60], why)
                continue
            globs.append(g)
        globs = tuple(globs)
        keep = _parse_keep(rawkeep)
        _last_keep[0] = rawkeep
        _state.update(key=raw, globs=globs, keep=keep,
                      regex=tuple(_glob_regex(g) for g in globs),
                      sig=hashlib.sha1((
                          "\n".join(globs) + "|" + repr([(g, b) for g, _r, b
                                                         in keep])
                      ).encode()).hexdigest()[:12],
                      mirror=None, dirs={}, dirs_fresh=False)
    return _state["globs"]


def matches(relpath):
    """True when an active rule names this tree path."""
    if not active():
        return False
    rel = relpath.replace("\\", "/")
    return any(r.match(rel) for r in _state["regex"])


# ── The grey itself ──────────────────────────────────────

def derive_array(rgba, keep=()):
    """Grey version of an (h, w, 3|4) uint8 array: R = G = B = luma, alpha
    (if any) untouched. Returns a new RGBA array when the input has
    alpha, else RGB."""
    a = np.asarray(rgba)
    rgb = a[..., :3].astype(np.uint32)
    y = (rgb[..., 0] * _WR + rgb[..., 1] * _WG + rgb[..., 2] * _WB
         + 5000) // 10000
    y = y.astype(np.uint8)
    gam = [b[1] for b in keep if b[0] == "gamma"]
    tints = [b for b in keep if b[0] == "tint"]
    keep = tuple(b for b in keep if b[0] not in ("gamma", "tint"))
    if gam and gam[0] != 1.0:
        y = np.round(255.0 * (y / 255.0) ** gam[0]).astype(np.uint8)
    out = np.empty(a.shape, dtype=np.uint8)
    out[..., 0] = out[..., 1] = out[..., 2] = y
    if keep:
        w = _band_weight(a[..., :3], keep)[..., None]
        out[..., :3] = np.clip(
            y[..., None].astype(np.float32) * (1.0 - w)
            + a[..., :3].astype(np.float32) * w + 0.5, 0, 255
        ).astype(np.uint8)
    for _t, x0, y0, x1, y1, bright, tint, strength in tints:
        h_, w_ = y.shape
        ys, xs = slice(int(y0 * h_), int(y1 * h_)), slice(int(x0 * w_),
                                                          int(x1 * w_))
        part = out[ys, xs, :3].astype(np.float32)
        lum = y[ys, xs].astype(np.float32) / 255.0
        m = np.clip((lum - bright) / max(1.0 - bright, 1e-3), 0, 1)
        m = (m * m * (3 - 2 * m) * strength)[..., None]
        out[ys, xs, :3] = np.clip(
            part * (1 - m) + (np.array(tint, np.float32)
                              * lum[..., None]) * m + 0.5, 0, 255
        ).astype(np.uint8)
    if a.shape[-1] > 3:
        out[..., 3] = a[..., 3]
    return out


def grey_surface(surface):
    """A grey copy of a pygame surface (same size, alpha and colour key
    kept). The same luma as the derived files."""
    import pygame
    s = surface
    if s.get_bitsize() not in (24, 32):
        t = pygame.Surface(s.get_size(), pygame.SRCALPHA, 32)
        t.blit(s, (0, 0))
        s = t
    out = s.copy()
    arr = pygame.surfarray.pixels3d(out)
    arr[:] = derive_array(pygame.surfarray.array3d(s))
    del arr
    return out


def _write_grey(src, dst, keep=()):
    import pygame
    img = pygame.image.load(src)
    w, h = img.get_size()
    rgba = pygame.Surface((w, h), pygame.SRCALPHA, 32)
    rgba.blit(img, (0, 0))
    rgb = pygame.surfarray.array3d(rgba)
    alpha = pygame.surfarray.array_alpha(rgba)
    out = pygame.Surface((w, h), pygame.SRCALPHA, 32)
    ra = pygame.surfarray.pixels3d(out)
    # surfarray is (x, y); `derive_array` takes image rows and columns, so
    # a tint's region (shares of x and y) lands where it was written. Until
    # work order 439 the two were read crosswise; the main menu's region in
    # monochrome/mod.json was swapped with this fix, so its picture is the
    # same pixel for pixel
    ra[:] = derive_array(rgb.transpose(1, 0, 2), keep).transpose(1, 0, 2)
    del ra
    aa = pygame.surfarray.pixels_alpha(out)
    aa[:] = alpha
    del aa
    tmp = dst + ".%d.%d.tmp.png" % (os.getpid(), threading.get_ident())
    try:
        pygame.image.save(out, tmp)
        _carry_text(src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):             # a failed save leaves no half file
            try:
                os.remove(tmp)
            except OSError:
                pass


def _carry_text(src, tmp):
    """The source PNG's text chunks onto the grey copy. A painted frame
    names its layout in one (`frameslot.CHUNK`); without it the grey frame
    was refused as "no layout hash" and the screen drew no picture at all
    (the Hall of Fame under the monochrome mod, 30 November 2026)."""
    try:
        from PIL import PngImagePlugin
        # PngImageFile, not Image.open: only the text chunks are read, and
        # the picture-load inventory (006d) counts the latter
        with PngImagePlugin.PngImageFile(src) as im:
            text = dict(getattr(im, "text", None) or {})
        if not text:
            return
        info = PngImagePlugin.PngInfo()
        for k, v in text.items():
            info.add_text(k, v)
        with PngImagePlugin.PngImageFile(tmp) as im:
            im.load()
            im.save(tmp, "PNG", pnginfo=info)
    except Exception as e:                  # the grey picture stays as it is
        _warn_once("text:" + str(src), "artfilter: text chunks of %s not "
                   "carried (%s)", src, e)


def cache_dir():
    return os.path.join(usermod.user_dir(), "cache", "derived")


def derive_path(src, keep=()):
    """The grey PNG of the picture file `src` (made once), or `src` itself
    when it cannot be read or the cache cannot be written."""
    if not src or not str(src).lower().endswith(usermod.IMAGE_EXT):
        return src          # a rule like "**" also names fonts and data
    if src in _failed:
        return src
    try:
        st = os.stat(src)
        key = "%s|%d|%d|%d|%r" % (os.path.abspath(src), st.st_size,
                                  st.st_mtime_ns, RULE_VERSION, keep)
        dst = os.path.join(cache_dir(),
                           hashlib.sha1(key.encode()).hexdigest() + ".png")
        if os.path.isfile(dst):
            return dst
        os.makedirs(cache_dir(), exist_ok=True)
        _write_grey(src, dst, keep)
        _prune_once()
        return dst
    except Exception as e:                  # damaged picture, no cache dir
        _failed.add(src)
        _warn_once(src, "artfilter: %s not derived (%s), the original "
                   "stays", src, e)
        return src


#: The derived cache is bounded: a changed source or a new RULE_VERSION adds
#: a file and the old one is never asked for again. Once per run the oldest
#: files go until the folder is under the low mark.
CACHE_HIGH = 512 * 1024 * 1024
CACHE_LOW = 384 * 1024 * 1024
_pruned = [False]


def _prune_once():
    if _pruned[0]:
        return
    _pruned[0] = True
    try:
        files = []
        for e in os.scandir(cache_dir()):
            if e.is_file() and e.name.endswith(".png"):
                st = e.stat()
                files.append((st.st_mtime, st.st_size, e.path))
        total = sum(f[1] for f in files)
        if total <= CACHE_HIGH:
            return
        for _mt, size, path in sorted(files):
            os.remove(path)
            total -= size
            if total <= CACHE_LOW:
                break
    except OSError:
        pass


def apply(relpath, path):
    """What `Resources.resolve` returns for `relpath` whose winning file is
    `path`: the grey file when a rule names it, else `path`."""
    if path and active() and matches(relpath):
        return derive_path(path, keep_for(relpath))
    return path


# ── Mirror root and directories ──────────────────────────

def _mirror_parent():
    return os.path.join(cache_dir(), "mirror")


def _dirs_parent():
    return os.path.join(cache_dir(), "mirror_dirs")


def _link(target, link):
    if not (_inside(_mirror_parent(), link) or _inside(_dirs_parent(), link)):
        _warn_once(link, "artfilter: mirror entry %s is outside the mirror "
                   "folder, left out", link)
        return
    try:
        if os.path.islink(link) and os.readlink(link) == target:
            return
        os.makedirs(os.path.dirname(link), exist_ok=True)
        if os.path.lexists(link):
            os.remove(link)
        try:
            os.symlink(target, link)
        except OSError:                                  # e.g. Windows
            shutil.copyfile(target, link)
    except OSError as e:
        _warn_once(link, "artfilter: mirror entry %s failed (%s)", link, e)


MAX_MIRROR_FILES = 3000
#: Appended to the mirror folders' names. The background tool that makes the
#: grey pictures ahead sets its own, so its rebuild never deletes the links
#: a running game stands on (a mod with the same rules shares the name).
MIRROR_TAG = ""


def _inside(base, path):
    """`path` lies under `base` (a mirror entry must never leave it)."""
    base = os.path.abspath(base)
    return os.path.abspath(path).startswith(base + os.sep)


def mirror_root(sources):
    """A folder shaped like the tree holding the derived pictures of every
    file that an active rule matches in one of `sources` (roots, highest
    priority first), or None without a rule. Built once per rule set; a
    build that failed is not tried again (`""`)."""
    if not active():
        return None
    if _state["mirror"] is not None:
        return _state["mirror"] or None
    base = os.path.join(cache_dir(), "mirror", _state["sig"] + MIRROR_TAG)
    seen = set()
    try:
        # Rebuilt from nothing: a mod with the same rules but other pictures
        # (or a picture deleted since) must not be answered by the last
        # build's links, which stand FIRST in `roots()`.
        shutil.rmtree(base, ignore_errors=True)
        for root in sources:
            if not root or not os.path.isdir(root):
                continue
            for g in _state["globs"]:
                # root_dir: a root with [ ] * ? in its name is a folder, not
                # a pattern
                for rel in glob.glob(g, root_dir=root, recursive=True):
                    rel = rel.replace(os.sep, "/")
                    p = os.path.join(root, rel)
                    if rel in seen or not os.path.isfile(p) \
                            or not matches(rel):
                        continue
                    if len(seen) >= MAX_MIRROR_FILES:
                        _warn_once("mirror-cap", "artfilter: more than %d "
                                   "pictures match the derive rules; the "
                                   "rest are left in colour",
                                   MAX_MIRROR_FILES)
                        break
                    seen.add(rel)
                    d = derive_path(p, keep_for(rel))
                    if d != p:
                        _link(d, os.path.join(base, rel))
    except OSError as e:
        _warn_once("mirror", "artfilter: mirror root not built (%s)", e)
        _state["mirror"] = ""
        return None
    _state["mirror"] = base
    return base


def wants_dir(relpath):
    """True when an active rule reaches below the directory `relpath`."""
    prefix = relpath.replace("\\", "/").rstrip("/") + "/"
    return any(g.startswith(prefix) for g in active())


def derived_dir(relpath, src_dir):
    """`src_dir` rebuilt with the rule-matched files grey (the others
    linked as they are), for resources that load as a directory. Falls
    back to `src_dir`."""
    if not src_dir or not wants_dir(relpath):
        return src_dir
    if src_dir in _state["dirs"]:
        return _state["dirs"][src_dir]
    top = os.path.join(_dirs_parent(), _state["sig"] + MIRROR_TAG)
    out = os.path.join(top, relpath.replace("\\", "/").strip("/"))
    try:
        if not _state["dirs_fresh"]:        # rebuilt from nothing, like the
            shutil.rmtree(top, ignore_errors=True)      # mirror (a stale link)
            _state["dirs_fresh"] = True
        for dp, _dn, files in os.walk(src_dir):
            for f in files:
                p = os.path.join(dp, f)
                sub = os.path.relpath(p, src_dir).replace(os.sep, "/")
                rel = relpath.replace("\\", "/").rstrip("/") + "/" + sub
                _link(derive_path(p, keep_for(rel)) if matches(rel) else p,
                      os.path.join(out, sub))
    except OSError as e:
        _warn_once(src_dir, "artfilter: %s not derived (%s)", src_dir, e)
        out = src_dir
    _state["dirs"][src_dir] = out
    return out
