"""Certificates for downloads on Windows — work order 454

HD EXTENSION installer: the original has no downloads.

Python verifies a server against the root certificates already in the
Windows store. A fresh Windows holds few of them and fetches another only
when its own TLS asks, so a new player's first download from GitHub failed
(CERTIFICATE_VERIFY_FAILED). `truststore` lets Windows do the verifying.

Call `use()` before every `urlopen`: urllib keeps the TLS context of its
first request for the whole process.
"""
import sys


def use():
    if sys.platform != "win32":
        return
    try:
        import truststore
    except ImportError:  # run from source without it: Python's own check
        return
    truststore.inject_into_ssl()
