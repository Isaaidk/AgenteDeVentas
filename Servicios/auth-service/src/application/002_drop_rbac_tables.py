"""Move RBAC tables out of auth-service.

Las tablas `roles`, `permissions`, `role_permissions` y `tenant_members`
pertenecen al dominio de identidad de negocio (user-service). Este servicio
solo conserva autenticacion: `auth_users` y `refresh_tokens`.

No se edita `001_auth_schema` para preservar la historia de migraciones.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002_drop_rbac_tables"
down_revision = "001_auth_schema"
branch_labels = None
depends_on = None


def uuid_column() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def upgrade() -> None:
    op.drop_table("tenant_members")
    op.drop_table("role_permissions")
    op.drop_table("roles")
    op.drop_table("permissions")


def downgrade() -> None:
    op.create_table(
        "permissions",
        uuid_column(),
        sa.Column("code", sa.String(100), nullable=False, unique=True),
        sa.Column("description", sa.Text()),
    )
    op.create_table(
        "roles",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True)),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("description", sa.Text()),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "name", name="uq_roles_tenant_name"),
    )
    op.create_table(
        "role_permissions",
        uuid_column(),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("role_id", "permission_id"),
    )
    op.create_table(
        "tenant_members",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "user_id"),
    )
