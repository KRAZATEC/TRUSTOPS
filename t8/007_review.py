"""T8 review projections, UTC eligibility and scoped issuance receipts."""
from alembic import op
from pathlib import Path

revision="007_review"
down_revision="006_extraction"

def freshness(up):
    conn=op.get_bind()
    ddl=conn.exec_driver_sql("select pg_get_functiondef('evidence.readable'::regproc)").scalar_one()
    before="x.review_due is null or x.review_due>"
    after="coalesce(x.review_due,(x.confirmed_at at time zone 'UTC')::date+90)>"
    old,new=(before,after) if up else (after,before)
    if ddl.count(old)!=1:
        raise RuntimeError("Unexpected read policy")
    conn.exec_driver_sql(ddl.replace(old,new),execution_options={"no_parameters":True})

def upgrade():
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(),
                                  execution_options={"no_parameters":True})
    freshness(True)

def downgrade():
    freshness(False)
    op.execute("""
      drop function intake.download;
      drop schema review cascade;
      revoke execute on function trust.access(uuid) from trust_delivery;
    """)
