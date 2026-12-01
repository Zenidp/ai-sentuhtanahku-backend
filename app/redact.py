"""Sembunyikan API key / token dari string error — untuk log maupun respons client."""

import re

_PATTERNS = [
    (re.compile(r"AIza[0-9A-Za-z_\-]{10,}"), "AIza***REDACTED***"),
    (re.compile(r"AQ\.[0-9A-Za-z_\-]{16,}"), "AQ.***REDACTED***"),
    (re.compile(r"(sk-|xai-|nvapi-|csk-|gsk_)[0-9A-Za-z_\-]{6,}"), r"\1***REDACTED***"),
    (re.compile(r"(Bearer\s+)[0-9A-Za-z._\-]{6,}"), r"\1***REDACTED***"),
    # Account ID Cloudflare ikut muncul di URL error
    (re.compile(r"(/accounts/)[0-9a-f]{32}"), r"\1***"),
    # Password di connection string Postgres
    (re.compile(r"(postgres(?:ql)?://[^:/\s]+:)[^@\s]+@"), r"\1***@"),
]


def redact(text: object) -> str:
    s = str(text)
    for pattern, repl in _PATTERNS:
        s = pattern.sub(repl, s)
    return s
