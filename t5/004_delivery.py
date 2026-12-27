"""Add the transactional outbox, jobs, workflow receipts and WF-16."""
from pathlib import Path

from alembic import op

revision = "004_delivery"
down_revision = "003_evidence"

# Extend T4's transition guard only for the dedicated replay routine.
MARKER = " elsif old.processing='pending' and new.processing='processing' then"
REPLAY = """ elsif current_user='trust_delivery' and old.processing='failed' and new.processing='pending'
   and old.code in ('SCANNER_UNAVAILABLE','STORAGE_UNAVAILABLE','PARSER_TIMEOUT','LEASE_EXPIRED')
   and new.attempt=old.attempt and new.code is null and new.scan='pending' and new.extraction='pending'
 then return new;
"""


def guard(up):
    conn = op.get_bind()
    ddl = conn.exec_driver_sql("select pg_get_functiondef('evidence.guard_state()'::regprocedure)").scalar_one()
    before, after = (MARKER, REPLAY + MARKER) if up else (REPLAY + MARKER, MARKER)
    if ddl.count(before) != 1:
        raise RuntimeError("Unexpected evidence transition guard")
    conn.exec_driver_sql(ddl.replace(before, after), execution_options={"no_parameters": True})


def upgrade():
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(),
                                  execution_options={"no_parameters": True})
    guard(True)


def downgrade():
    guard(False)
    op.execute("""
        drop trigger t5_outbox on evidence.history;
        drop schema delivery cascade;
        drop policy delivery_lock on trust.organizations;
        drop policy delivery_scope on trust.organizations;
        drop policy delivery_scope on evidence.documents;
        drop policy delivery_scope on evidence.versions;
        drop policy delivery_scope on evidence.version_state;
        revoke usage on schema trust,evidence from trust_delivery;
        revoke select(id,active),update(name) on trust.organizations from trust_delivery;
        revoke select on evidence.documents,evidence.versions,evidence.version_state from trust_delivery;
        revoke update(current_version) on evidence.documents from trust_delivery;
        revoke update(processing,revision,code,changed_at,scan,extraction) on evidence.version_state from trust_delivery;
        revoke execute on function evidence.start_processing,evidence.fail,evidence.publish from trust_delivery;
        alter default privileges for role trust_delivery grant execute on functions to public;
        drop role trust_delivery,trust_ops,trust_reaper;
    """)
