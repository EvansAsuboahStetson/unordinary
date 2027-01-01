"""Transactional visitor quotas shared by all application workers."""
import hashlib
import hmac
import ipaddress
import os
import secrets
import time

from fastapi import HTTPException


def initialize(conn, *, create_tables=True):
    if create_tables:
        conn.execute("CREATE TABLE IF NOT EXISTS visitor_limit_config (id INTEGER PRIMARY KEY, salt TEXT NOT NULL)")
        conn.execute("""CREATE TABLE IF NOT EXISTS visitor_limit (
            bucket TEXT PRIMARY KEY, used INTEGER NOT NULL, expires INTEGER NOT NULL)""")
    conn.execute("INSERT INTO visitor_limit_config VALUES (1, ?) ON CONFLICT(id) DO NOTHING",
                 (secrets.token_hex(32),))


def edge_address(request):
    try:
        return ipaddress.ip_address(request.headers.get("cf-connecting-ip", ""))
    except ValueError:
        return None


def visitor(request):
    address = request.client.host if request.client else "unknown"
    if os.getenv("RENDER") == "true" and os.getenv("UNORDINARY_ENV") == "staging":
        edge = edge_address(request)
        if edge is None:
            raise HTTPException(503, "The visitor network could not be verified. Please try again later.")
        address = str(edge)
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return "unknown"
    if ip.version == 6:
        return str(ip.ipv4_mapped or ipaddress.ip_network((ip, 64), strict=False).network_address)
    return str(ip)


def consume(conn, request, scope, maximum, seconds):
    """Caller holds the write transaction. A zero duration is a pilot-wide quota."""
    now = int(time.time())
    conn.execute("DELETE FROM visitor_limit WHERE expires > 0 AND expires <= ?", (now,))
    salt = conn.execute("SELECT salt FROM visitor_limit_config WHERE id=1").fetchone()[0]
    bucket = hmac.new(salt.encode(), f"{scope}/{visitor(request)}".encode(), hashlib.sha256).hexdigest()
    row = conn.execute("SELECT used, expires FROM visitor_limit WHERE bucket=?", (bucket,)).fetchone()
    if row and row["used"] >= maximum:
        headers = {"Retry-After": str(max(1, row["expires"] - now))} if seconds else {}
        raise HTTPException(429, "Request limit reached for this network.", headers=headers)
    conn.execute("""INSERT INTO visitor_limit(bucket, used, expires) VALUES (?, 1, ?)
                    ON CONFLICT(bucket) DO UPDATE SET used=visitor_limit.used+1""",
                 (bucket, now + seconds if seconds else 0))
