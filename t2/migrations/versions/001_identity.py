from pathlib import Path
from alembic import op

revision = "001_identity"
down_revision = None


def upgrade():
    sql = Path(__file__).with_suffix(".sql").read_text()
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def downgrade():
    # Disposable lab only. Roles are cluster-wide.
    op.execute("DROP SCHEMA trust CASCADE")
    for owner in ("trust_entry", "trust_migration"):
        op.execute(f"ALTER DEFAULT PRIVILEGES FOR ROLE {owner} GRANT EXECUTE ON FUNCTIONS TO PUBLIC")
    op.execute("DROP ROLE trust_api, trust_dispatch, trust_worker_backend, trust_lifecycle, trust_entry, trust_migration")
