#!/usr/bin/env python3
"""Take single files out of a zip that stays on the server — work order 450.

HD EXTENSION installer. The base pack is one stored zip of about 1.9 GB on a
GitHub release, and `basepack.json` names every file in it. After a release
that changes a few pictures, only those are fetched: HTTP range requests
read the zip's directory, then the runs of bytes that hold the wanted files.
A server that does not answer a range with 206 raises `OSError`; the caller
then loads the whole zip, as before.
"""
import io
import struct
import urllib.request
import zipfile
import zlib

import winroots

#: Wanted files closer together than this come in one request.
GAP = 256 * 1024
#: The most one request asks for (a single larger file still comes whole).
RUN = 32 * 1024 ** 2
#: Read ahead for the zip's directory, which stands at its end.
TAIL = 1024 ** 2


class Remote(io.RawIOBase):
    """The zip as a seekable file; the end of it is read once and kept."""

    def __init__(self, url, timeout=60):
        self.url, self.timeout, self.pos = url, timeout, 0
        first, total = self._get(0, 0)
        self.size = total
        self.tail_at = max(0, total - TAIL)
        self.tail = self._get(self.tail_at, total - 1)[0]

    def _get(self, start, end):
        req = urllib.request.Request(
            self.url, headers={"Range": f"bytes={start}-{end}"})
        winroots.use()
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            if resp.status != 206:
                raise OSError("the server sends no parts of a file")
            total = int(resp.headers["Content-Range"].rsplit("/", 1)[1])
            data = resp.read()
        if len(data) != end - start + 1:
            raise OSError("a part arrived short")
        return data, total

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + {0: 0, 1: self.pos, 2: self.size}[whence]
        return self.pos

    def span(self, start, end):
        """Bytes start..end-1."""
        if start >= self.tail_at:
            return self.tail[start - self.tail_at:end - self.tail_at]
        return self._get(start, end - 1)[0]

    def read(self, n=-1):
        end = self.size if n is None or n < 0 else min(self.size, self.pos + n)
        if end <= self.pos:
            return b""
        data = self.span(self.pos, end)
        self.pos = end
        return data


def runs(spans):
    """[(start, end, [name, …])] from [(start, end, name)], near ones
    joined into one request."""
    out = []
    for start, end, name in sorted(spans):
        if out and start - out[-1][1] <= GAP and end - out[-1][0] <= RUN:
            out[-1] = (out[-1][0], end, out[-1][2] + [name])
        else:
            out.append((start, end, [name]))
    return out


def fetch(url, names, take, timeout=60):
    """Call `take(name, bytes)` for each of `names` out of the zip at `url`.
    `OSError`, `ValueError`, `KeyError` or `zipfile.BadZipFile` when that
    cannot be done."""
    remote = Remote(url, timeout)
    with zipfile.ZipFile(remote) as z:
        infos = {i.filename: i for i in z.infolist()}
        # where each entry ends: the next one's header, or the directory
        starts = sorted(i.header_offset for i in infos.values())
        ends = dict(zip(starts, starts[1:] + [z.start_dir]))
    spans = [(infos[n].header_offset, ends[infos[n].header_offset], n)
             for n in names]
    for start, end, inside in runs(spans):
        block = remote.span(start, end)
        for name in inside:
            info = infos[name]
            at = info.header_offset - start
            head = block[at:at + 30]
            if len(head) != 30 or head[:4] != b"PK\x03\x04":
                raise ValueError(f"no file header for {name}")
            name_len, extra_len = struct.unpack("<HH", head[26:30])
            at += 30 + name_len + extra_len
            data = block[at:at + info.compress_size]
            if info.compress_type == zipfile.ZIP_DEFLATED:
                data = zlib.decompress(data, -15)
            elif info.compress_type != zipfile.ZIP_STORED:
                raise ValueError(f"{name}: unknown compression")
            take(name, data)
