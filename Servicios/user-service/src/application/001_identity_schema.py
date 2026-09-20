"""Create identity, roles and multi-tenant schema for user-service."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001_identity_schema"
down_revision = None
branch_labels = None
depends_on = None


def uuid_column() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def upgrade() -> None:
    op.create_table(
        "users",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("auth_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_users_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_users_tenant_id"),
        sa.UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
        sa.UniqueConstraint("auth_user_id", name="uq_users_auth_user_id"),
    )
    op.create_table(
        "roles",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_roles_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_roles_tenant_id"),
        sa.UniqueConstraint("tenant_id", "name", name="uq_roles_tenant_name"),
    )
    op.create_table(
        "permissions",
        uuid_column(),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("description", sa.Text()),
        sa.UniqueConstraint("code", name="uq_permissions_code"),
    )
    op.create_table(
        "role_permissions",
        uuid_column(),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_role_permissions_role", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"], name="fk_role_permissions_permission", ondelete="CASCADE"),
        sa.UniqueConstraint("role_id", "permission_id", name="uq_role_permissions"),
    )
    op.create_table(
        "user_roles",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_user_roles_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["users.tenant_id", "users.id"],
            name="fk_user_roles_user_tenant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "role_id"],
            ["roles.tenant_id", "roles.id"],
            name="fk_user_roles_role_tenant",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("user_id", "role_id", name="uq_user_roles"),
    )

    indexes = (
        ("idx_users_tenant_id", "users", ["tenant_id"]),
        ("idx_users_auth_user_id", "users", ["auth_user_id"]),
        ("idx_roles_tenant_id", "roles", ["tenant_id"]),
        ("idx_role_permissions_role_id", "role_permissions", ["role_id"]),
        ("idx_user_roles_tenant_id", "user_roles", ["tenant_id"]),
        ("idx_user_roles_user_id", "user_roles", ["user_id"]),
    )
    for name, table, columns in indexes:
        op.create_index(name, table, columns)


def downgrade() -> None:
    for name, table in (
        ("idx_user_roles_user_id", "user_roles"),
        ("idx_user_roles_tenant_id", "user_roles"),
        ("idx_role_permissions_role_id", "role_permissions"),
        ("idx_roles_tenant_id", "roles"),
        ("idx_users_auth_user_id", "users"),
        ("idx_users_tenant_id", "users"),
    ):
        op.drop_index(name, table_name=table)
    for table in ("user_roles", "role_permissions", "permissions", "roles", "users"):
        op.drop_table(table)
