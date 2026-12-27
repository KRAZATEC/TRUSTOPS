"""T4 synthetic evidence persistence."""
from pathlib import Path
from alembic import op

revision = "003_evidence"
down_revision = "002_workspace"


def upgrade():
    sql = Path(__file__).with_suffix(".sql").read_text()
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def downgrade():
    # Dedicated lab only. Remove the schema and its owned objects together.
    op.execute("DROP SCHEMA evidence CASCADE")
    op.execute("DROP FUNCTION trust.evidence_actor(uuid,uuid)")
    op.execute("REVOKE EXECUTE ON FUNCTION trust.access(uuid),trust.discover() FROM trust_evidence")
    op.execute("REVOKE USAGE ON SCHEMA trust FROM trust_evidence")
    op.execute("ALTER DEFAULT PRIVILEGES FOR ROLE trust_evidence GRANT EXECUTE ON FUNCTIONS TO PUBLIC")
    op.execute("DROP ROLE trust_evidence")
