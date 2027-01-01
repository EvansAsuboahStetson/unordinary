"""Portable household archive and transactional erasure."""
import base64
import hashlib
import json
import secrets
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from . import household

SCHEMA = "CREATE TABLE IF NOT EXISTS removed_household (fingerprint TEXT PRIMARY KEY)"
DIRECT = ("household_preferences", "household_saved", "household_completed",
          "play_session", "creation_draft", "draft_trial", "household_trial_video",
          "household_security_event", "first_play_seen", "journey_stop", "journey_courier", "journey_draft")
OWNED = "SELECT experience_id FROM experience_owner WHERE household_id=?"


# This exact payload was written by earlier releases when a household was deleted.
WITHDRAWN_PAYLOAD = json.dumps(dict(title="Withdrawn activity",description="",steps=[],
    materials=[],safety="",category="game",minutes=0,min_players=0,max_players=0,setting="either",mood=""))


def initialize_withdrawals(c):
    c.execute("""CREATE TABLE IF NOT EXISTS withdrawn_experience (
        experience_id TEXT PRIMARY KEY REFERENCES experience(id) ON DELETE CASCADE)""")
    c.execute("""INSERT INTO withdrawn_experience(experience_id)
        SELECT id FROM experience WHERE status='pending' AND payload=?
        ON CONFLICT(experience_id) DO NOTHING""", (WITHDRAWN_PAYLOAD,))
    # A previous release allowed moderation to reopen a deleted activity.
    c.execute("""UPDATE review SET state='unpublished',version=version+1,reason=''
        WHERE state<>'unpublished' AND experience_id IN (SELECT experience_id FROM withdrawn_experience)""")


def fingerprint(actor):
    return hashlib.sha256(actor.encode()).hexdigest()


def records(c, sql, actor):
    rows = []
    for row in c.execute(sql, (actor,)):
        item = dict(row)
        if "content" in item:
            item["content_base64"] = base64.b64encode(item.pop("content")).decode()
        if "payload" in item:
            item["payload"] = json.loads(item["payload"])
        rows.append(item)
    return rows


def export(c, actor):
    archive = {"format_version": 1, "household": records(c,
        "SELECT id,username,created_at FROM household WHERE id=?", actor)[0]}
    for table in DIRECT:
        archive[table] = records(c, f"SELECT * FROM {table} WHERE household_id=?", actor)
    archive["experiences"] = records(c, f"SELECT * FROM experience WHERE id IN ({OWNED})", actor)
    for table in ("review", "submission_trial", "video", "review_event", "passport_country"):
        archive[table] = records(c, f"SELECT * FROM {table} WHERE experience_id IN ({OWNED})", actor)
    archive["homecomings"] = records(c, """SELECT e.* FROM homecoming_event e JOIN journey_stop s
        ON s.journey_id=e.journey_id WHERE s.position=0 AND s.household_id=?""", actor)
    return archive


def erase(c, actor):
    # Preserve foreign keys for other families' journals, remixes and passport history.
    # Substitute anonymous authorship only for shared structural records.
    origin_trips = "SELECT journey_id FROM journey_stop WHERE position=0 AND household_id=?"
    for table in ("homecoming", "homecoming_event"):
        c.execute(f"DELETE FROM {table} WHERE journey_id IN ({origin_trips})", (actor,))
    c.execute("""UPDATE journey SET digest=NULL,expires=NULL,revision=revision+1
                 WHERE id IN (SELECT journey_id FROM journey_handoff WHERE steward=?)""", (actor,))
    shared = ("journey_stop", "legacy_claim")
    if any(c.execute(f"SELECT 1 FROM {t} WHERE household_id=?", (actor,)).fetchone() for t in shared):
        anon = str(uuid4())
        c.execute("INSERT INTO household(id,username,password_hash) VALUES(?,?,?)",
                  (anon, "removed-"+anon, household.hash_password(secrets.token_urlsafe(48))))
        for table in shared:
            c.execute(f"UPDATE {table} SET household_id=? WHERE household_id=?", (anon, actor))
    c.execute("""UPDATE journey SET receiver=NULL,pending=NULL,digest=NULL,expires=NULL,revision=revision+1
                 WHERE receiver=? OR pending IN ("""+OWNED+")", (actor, actor))
    c.execute("""UPDATE journey_handoff SET steward=(SELECT household_id FROM journey_stop s
                 WHERE s.journey_id=journey_handoff.journey_id AND s.position=0),deadline=0
                 WHERE steward=?""", (actor,))
    for table in ("video", "submission_trial", "remix_origin", "passport_country", "journey_play_ack"):
        c.execute(f"DELETE FROM {table} WHERE experience_id IN ({OWNED})", (actor,))
    c.execute(f"UPDATE review_event SET reason='' WHERE experience_id IN ({OWNED})", (actor,))
    c.execute(f"UPDATE review SET state='unpublished',version=version+1,reason='' WHERE experience_id IN ({OWNED})", (actor,))
    c.execute(f"""INSERT INTO withdrawn_experience(experience_id) {OWNED}
                  ON CONFLICT(experience_id) DO NOTHING""", (actor,))
    c.execute(f"""UPDATE experience SET payload=?,change_note=CASE WHEN parent_id IS NULL THEN NULL ELSE '' END
                 WHERE id IN ({OWNED})""", (WITHDRAWN_PAYLOAD, actor))
    for table in ("experience_owner","household_saved","household_completed","household_trial_video",
                  "play_session","journey_courier"):
        c.execute(f"DELETE FROM {table} WHERE household_id=?", (actor,))
    c.execute("DELETE FROM video_generation WHERE owner_scope=?", (actor,))
    c.execute("INSERT OR IGNORE INTO removed_household VALUES(?)", (fingerprint(actor),))
    c.execute("DELETE FROM household WHERE id=?", (actor,))


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str | None = None
    confirmation: str | None = None


def router(store, require, *, managed=False):
    api = APIRouter(prefix="/api/household/data")

    @api.get("")
    def download(actor=Depends(require)):
        with store.connection() as c:
            c.execute("BEGIN")
            if not actor or not c.execute("SELECT 1 FROM household WHERE id=?", (actor,)).fetchone():
                raise HTTPException(401, "Sign in to your household.")
            return JSONResponse(export(c, actor), headers={
                "Content-Disposition": 'attachment; filename="unordinary-household.json"'})

    @api.delete("")
    def delete(confirmation: Confirmation, request: Request, actor=Depends(require)):
        if not actor or request.headers.get("X-Household-Context") != actor:
            raise HTTPException(409, "Reopen your household account before deleting.")
        with store.connection() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT username FROM household WHERE id=?", (actor,)).fetchone()
            if not row:
                raise HTTPException(401, "Sign in to your household.")
            if managed and confirmation.confirmation != "DELETE":
                raise HTTPException(400, "Type DELETE to confirm.")
            if not managed and confirmation.username != row[0]:
                raise HTTPException(400, "Enter the signed-in household username to confirm.")
            erase(c, actor)
        return {"deleted": True}

    return api
