import json
from alembic import op
import sqlalchemy as sa
from fraudshield.api import cards, shops, categories

revision = "v3"
down_revision = "v2"


def upgrade():
    for k, v in {**cards, **shops}.items():
        op.get_bind().execute(
            sa.text(
                "INSERT INTO demo_profiles VALUES (:name,:kind,CAST(:a AS jsonb)) ON CONFLICT DO NOTHING"
            ),
            {
                "name": k,
                "kind": "merchant" if k in shops else "customer",
                "a": json.dumps({"location": v[-2:], "category": categories.get(k)}),
            },
        )
    op.execute(
        "CREATE VIEW prediction_audit AS SELECT sid,eid,body->>'model_version' AS model_version,body->>'score' AS score,body->>'action' AS action, body->'reasons' AS explanation FROM events"
    )
    op.execute(
        """CREATE FUNCTION protect_payment_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Payment audit is append only'; END $$"""
    )
    for table in ("reviews", "events", "verification"):
        op.execute(
            f"CREATE TRIGGER no_overwrite BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION protect_payment_audit()"
        )
