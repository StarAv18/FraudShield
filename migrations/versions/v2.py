from alembic import op

revision = "v2"
down_revision = "v1"


def upgrade():
    op.execute(
        "CREATE TABLE IF NOT EXISTS sparkov_models(version text PRIMARY KEY,payload jsonb NOT NULL)"
    )
    op.execute(
        "CREATE TABLE verification(sid varchar,eid varchar,attempt integer,body jsonb NOT NULL, PRIMARY KEY(sid,eid,attempt),FOREIGN KEY(sid,eid) REFERENCES events(sid,eid))"
    )
    op.execute("CREATE INDEX events_card ON events (sid, (body->>'demo_card_id'))")
    op.execute("CREATE INDEX events_clock ON events (sid, (body->>'event_time'))")
    op.execute(
        "CREATE TABLE demo_profiles (name text primary key,kind text,attributes jsonb)"
    )
    op.execute(
        "CREATE TABLE model_health (version text, day date, errors bigint default 0, primary key(version,day))"
    )
