"""T7. Claim-only object lookup and atomic failed-attempt measurements."""
from alembic import op
from pathlib import Path

revision="006_extraction"
down_revision="005_intake"

# Keep T5's lease, replay and retry logic. Only insert observations after
# authentication and live fence checks, before the failure state is chosen.
MARK="   next_stage:=payload->>'stage';"
HOOK="""
   if scan_data is not null then
     if delivery.observe_failure(t,v,n,scan_data,parsed) then
        problem:='DIGEST_MISMATCH';
     end if;
   end if;"""

def hook(up):
    conn=op.get_bind()
    sql=conn.exec_driver_sql("select pg_get_functiondef('delivery.resolve'::regproc)").scalar_one()
    old,new=(MARK,MARK+HOOK) if up else (MARK+HOOK,MARK)
    if sql.count(old)!=1:
        raise RuntimeError("Unexpected delivery routine")
    conn.exec_driver_sql(sql.replace(old,new),execution_options={"no_parameters":True})
    # Permanent parse failures preserve a completed clean scan. Invalid
    # signatures rejected before scanning retain the original pending state.
    ddl=conn.exec_driver_sql("select pg_get_functiondef('evidence.fail'::regproc)").scalar_one()
    before="when 'PARSER_TIMEOUT' then 'clean' else 'pending' end"
    after="""when 'PARSER_TIMEOUT' then 'clean'
     else case when exists(select from evidence.observations o where o.org=t and o.version_id=v
       and o.attempt=s.attempt and o.stage='scan' and o.verdict='clean')
       then 'clean' else 'pending' end end"""
    old,new=(before,after) if up else (after,before)
    if ddl.count(old)!=1:
        raise RuntimeError("Unexpected failure routine")
    conn.exec_driver_sql(ddl.replace(old,new),execution_options={"no_parameters":True})

def upgrade():
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(),
                                  execution_options={"no_parameters":True})
    hook(True)

def downgrade():
    hook(False)
    op.execute("""
    drop function delivery.claim_bound,delivery.observe_failure;
    drop policy measured_failure on evidence.observations;
    revoke insert on evidence.observations from trust_delivery;
    """)
