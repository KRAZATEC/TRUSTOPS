"""Available only inside the disposable questionnaire target."""
from pathlib import Path
from alembic import op

revision = "008_questionnaire"
down_revision = "007_review"


def upgrade():
    op.get_bind().exec_driver_sql(Path(__file__).with_suffix(".sql").read_text(),
                                  execution_options={"no_parameters": True})


def downgrade():
    op.execute("""
        lock table survey.forms in access exclusive mode;
        do $$begin
          if exists(select from survey.forms) then
            raise exception 'refusing rollback of populated questionnaires';
          end if;
        end$$;
        drop schema survey cascade;
        revoke execute on function trust.discover(),trust.access(uuid) from survey_lab,survey_writer;
        revoke usage on schema trust from survey_lab,survey_writer;
        drop role survey_lab,survey_writer;
    """)
