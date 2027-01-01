# PostgreSQL and the phone rehearsal

The FastAPI application serves a mobile web interface. A phone uses the HTTPS address of the Render web service. Use staging with operator-managed adult test accounts and synthetic activity records while the family pilot awaits independent security, privacy and safeguarding review.

## Local PostgreSQL

Start the standalone database with a fresh password, then run the app against it from the same shell. The port binds only to loopback. Use a separate database for automated tests.

```sh
export UNORDINARY_PG_PASSWORD="$(openssl rand -hex 24)"
docker compose -p unordinary-pg -f compose.postgres.yaml up -d --wait
export DATABASE_URL="postgresql://unordinary:${UNORDINARY_PG_PASSWORD}@127.0.0.1:55438/unordinary"
export UNORDINARY_VIDEO_UPLOADS=0
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8182 --no-access-log
```

Keep the password in a private environment file if reusing the local volume. Supplying a new password to an initialized container does not rotate the database password. Setting DATABASE_URL selects PostgreSQL. With the variable unset, the local SQLite path continues to work. PostgreSQL initialization applies versioned schema changes transactionally and seeds the editorial catalog. Existing SQLite household data stays in its original database. The older offline snapshot rehearsal uses a separate schema.

For the Descope phone rehearsal, use the same dedicated project, flows, and exact issuer as the hosted Blueprint. Supply an operator roster as a private environment variable or file as described in BETA_AUTH.md. Hosted startup creates a new empty household workspace for each approved household actor missing from the staging database. Keep each actor ID stable across deployments and unique per household.

## Render staging

The Blueprint creates one web process and a dedicated PostgreSQL database with external database connections disabled. Managed household sessions persist in PostgreSQL across restarts and last up to seven days. Admin grants are process-local and require sign-in after a restart.

Supply UNORDINARY_IDENTITY_ROSTER_JSON via Render's manual secret environment settings using the roster format in BETA_AUTH.md. Only include approved testers. Keep emails, tokens, passwords, and live roster entries out of Git. The public health endpoint checks database readiness. The catalog and moderation endpoints require the appropriate session. Uploads are disabled.

Test the live HTTPS origin on an iPhone and an Android phone: open a household email link, load Discover, record and save an activity, sign out, sign back in, and verify persistence. Check a second household cannot see the first household's records. Confirm the household cannot load the moderation queue and the administrator can load it after MFA. For family invitations, complete privacy and safeguarding review, verified account recovery, and backup restoration against the target environment. The free Render database is suitable for a disposable rehearsal: it expires after 30 days and has no managed backups.

## Pilot interest and visitor checks

Interest requests expire 30 days after signup. The app removes expired addresses on startup, hourly while running, and before adding or exporting requests. To handle an early removal, verify the request with the adult and use **Remove a pilot email** in the admin dashboard. Remove the address from any coordinator-held CSV copies as well.

For an external GET to the staging health endpoint, the response header `X-Unordinary-Visitor-Network` reports whether the Cloudflare visitor address reached the web process. It contains no address. If it reports `missing`, check the public ingress before opening sign-in or the interest form. Those endpoints require a valid edge address on Render.
