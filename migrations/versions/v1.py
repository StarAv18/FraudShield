from alembic import op

revision = "v1"
down_revision = None


def upgrade():
    op.execute(
        "CREATE TABLE sessions (id varchar primary key, revision integer not null)"
    )
    op.execute(
        "CREATE TABLE events (sid varchar, eid varchar, body json not null, primary key(sid,eid))"
    )
    op.execute(
        "CREATE TABLE reviews (sid varchar, eid varchar, version integer, body json not null, primary key(sid,eid,version))"
    )
