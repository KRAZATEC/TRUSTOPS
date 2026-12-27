"""Restricted projections for the workspace API."""
from alembic import op

revision = "002_workspace"
down_revision = "001_identity"


def upgrade():
    op.execute("""
    grant create on schema trust to trust_entry;
    set local role trust_entry;
    create function trust.workspaces() returns table(id uuid,name text,slug text,timezone text,
      membership_id uuid,role trust.member_role) language sql stable security definer
      set search_path=pg_catalog,pg_temp as $$
      select o.id,o.name,o.slug,o.timezone,d.member,d.role
      from trust.discover() d join trust.organizations o on o.id=d.org
    $$;
    create function trust.roster(t uuid) returns table(id uuid,display_name text,
      role trust.member_role,state trust.member_state,revision bigint)
      language sql stable security definer set search_path=pg_catalog,pg_temp as $$
      select m.id,u.display_name,m.role,m.state,m.revision
      from trust.memberships m join trust.users u on u.id=m.user_id
      where m.org=t and trust.access(t) in ('owner','security_admin')
    $$;
    create function trust.invite_receipt(t uuid,iid uuid,h bytea)
      returns table(expires_at timestamptz,fresh boolean) language sql stable security definer
      set search_path=pg_catalog,pg_temp as $$
      select i.expires_at,i.token_hash=h and i.state='pending' from trust.invitations i
      join trust.memberships m on m.org=t and m.id=i.invited_by
      where i.org=t and i.id=iid and m.user_id=trust.actor()
        and trust.access(t) in ('owner','security_admin')
    $$;
    create function trust.active_identity() returns boolean language sql stable security definer
      set search_path=pg_catalog,pg_temp as $$ select trust.actor() is not null $$;
    revoke execute on function trust.workspaces(),trust.roster(uuid),
        trust.invite_receipt(uuid,uuid,bytea),trust.active_identity() from public;
    grant execute on function trust.workspaces(),trust.roster(uuid),
        trust.invite_receipt(uuid,uuid,bytea),trust.active_identity() to trust_api;
    reset role;
    revoke create on schema trust from trust_entry;
    """)


def downgrade():
    op.execute("""drop function trust.workspaces(),trust.roster(uuid),
        trust.invite_receipt(uuid,uuid,bytea),trust.active_identity()""")
