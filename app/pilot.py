"""Public pilot interest list and private spreadsheet export."""
from datetime import datetime, timedelta, timezone
import csv
from io import StringIO
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, StrictBool

from . import visitor_limits

INTEREST_PER_NETWORK = 5

SCHEMA = """CREATE TABLE IF NOT EXISTS pilot_interest (
 email TEXT PRIMARY KEY, requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""


class InterestEmail(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[A-Za-z0-9][A-Za-z0-9._%+\-]*@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)+$")


class Interest(InterestEmail):
    adult: StrictBool


def purge_expired(conn):
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    conn.execute("DELETE FROM pilot_interest WHERE requested_at < ?", (cutoff.strftime("%Y-%m-%d %H:%M:%S"),))


def router(store):
    api = APIRouter()

    @api.post("/api/pilot-interest")
    def request_invite(data: Interest, request: Request):
        if not data.adult:
            raise HTTPException(422, "An adult must request the invitation.")
        with store.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            purge_expired(conn)
            visitor_limits.consume(conn, request, "interest-attempts", 10, 3600)
            if conn.execute("SELECT 1 FROM pilot_interest WHERE email=?", (data.email.lower(),)).fetchone():
                return {"received": True}
            visitor_limits.consume(conn, request, "interest-entries", INTEREST_PER_NETWORK, 0)
            if conn.execute("SELECT count(*) FROM pilot_interest").fetchone()[0] >= 1000:
                raise HTTPException(429, "The pilot interest list is full.")
            conn.execute("INSERT INTO pilot_interest(email) VALUES(?) ON CONFLICT(email) DO NOTHING",
                         (data.email.lower(),))
        return {"received": True}
    return api


def export(store):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Adult email", "Requested at (UTC)"])
    with store.connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        purge_expired(conn)
        for row in conn.execute("SELECT email, requested_at FROM pilot_interest ORDER BY requested_at,email"):
            writer.writerow([row["email"], row["requested_at"]])
    return Response(output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="unordinary-pilot.csv"'})
