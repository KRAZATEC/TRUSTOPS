"""T6. Private lookup of verified reservations and idempotent receipts."""
from pathlib import Path
from alembic import op

revision = "005_intake"
down_revision = "004_delivery"


def upgrade():
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(),
                                  execution_options={"no_parameters": True})


def downgrade():
    op.execute("""
        drop schema intake cascade;
        drop policy intake_receipts on delivery.outbox;
        revoke select(org,id,version_id) on delivery.outbox from trust_evidence;
        revoke usage on schema delivery from trust_evidence;
        drop role trust_intake;
    """)
