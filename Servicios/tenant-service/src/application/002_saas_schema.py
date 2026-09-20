"""Create the SaaS Sales Agent schema."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002_saas_schema"
down_revision = "001_baseline"
branch_labels = None
depends_on = None


def uuid_column() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def jsonb_column(name: str, nullable: bool = False) -> sa.Column:
    return sa.Column(name, postgresql.JSONB(), nullable=nullable, server_default=sa.text("'{}'::jsonb"))


def upgrade() -> None:
    op.create_table(
        "users",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_users_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
    )
    op.create_table(
        "agents",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("system_prompt", sa.Text()),
        jsonb_column("config"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_agents_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_agents_tenant_id"),
    )
    op.create_table(
        "agent_tools",
        uuid_column(),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        jsonb_column("config"),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], name="fk_agent_tools_agent", ondelete="CASCADE"),
        sa.UniqueConstraint("agent_id", "name", name="uq_agent_tools_agent_name"),
    )
    op.create_table(
        "customers",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(40)),
        sa.Column("email", sa.String(320)),
        jsonb_column("metadata"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_customers_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_customers_tenant_id"),
        sa.UniqueConstraint("tenant_id", "phone", name="uq_customers_tenant_phone"),
        sa.UniqueConstraint("tenant_id", "email", name="uq_customers_tenant_email"),
    )
    op.create_table(
        "products",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("sku", sa.String(100)),
        sa.Column("description", sa.Text()),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        jsonb_column("metadata"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_products_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_products_tenant_id"),
        sa.UniqueConstraint("tenant_id", "sku", name="uq_products_tenant_sku"),
    )
    op.create_table(
        "product_variants",
        uuid_column(),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("sku", sa.String(100), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        jsonb_column("metadata"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], name="fk_product_variants_product", ondelete="CASCADE"),
        sa.UniqueConstraint("product_id", "sku", name="uq_product_variants_product_sku"),
    )
    op.create_table(
        "conversations",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("channel", sa.String(30), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_conversations_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "customer_id"], ["customers.tenant_id", "customers.id"], name="fk_conversations_customer_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "agent_id"], ["agents.tenant_id", "agents.id"], name="fk_conversations_agent_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_conversations_tenant_id"),
    )
    op.create_table(
        "messages",
        uuid_column(),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        jsonb_column("metadata"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], name="fk_messages_conversation", ondelete="CASCADE"),
    )
    op.create_table(
        "calls",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True)),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True)),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True)),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("provider_call_id", sa.String(255), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("started_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("ended_at", sa.TIMESTAMP(timezone=True)),
        jsonb_column("metadata"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_calls_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "conversation_id"], ["conversations.tenant_id", "conversations.id"], name="fk_calls_conversation_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "customer_id"], ["customers.tenant_id", "customers.id"], name="fk_calls_customer_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "agent_id"], ["agents.tenant_id", "agents.id"], name="fk_calls_agent_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("provider", "provider_call_id", name="uq_calls_provider_call"),
    )
    op.create_table(
        "orders",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True)),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("total_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_orders_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "customer_id"], ["customers.tenant_id", "customers.id"], name="fk_orders_customer_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id", "conversation_id"], ["conversations.tenant_id", "conversations.id"], name="fk_orders_conversation_tenant", ondelete="RESTRICT"),
    )
    op.create_table(
        "order_items",
        uuid_column(),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_name", sa.String(255), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], name="fk_order_items_order", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], name="fk_order_items_product", ondelete="RESTRICT"),
    )
    op.create_table(
        "knowledge_bases",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_knowledge_bases_tenant", ondelete="RESTRICT"),
    )
    op.create_table(
        "knowledge_documents",
        uuid_column(),
        sa.Column("knowledge_base_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("source_type", sa.String(50), nullable=False),
        sa.Column("source_uri", sa.String(1000)),
        sa.Column("content", sa.Text()),
        jsonb_column("metadata"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_bases.id"], name="fk_knowledge_documents_knowledge_base", ondelete="CASCADE"),
    )
    op.create_table(
        "knowledge_chunks",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", postgresql.JSONB()),
        jsonb_column("metadata"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_knowledge_chunks_tenant", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], name="fk_knowledge_chunks_document", ondelete="CASCADE"),
    )
    op.create_table(
        "integrations",
        uuid_column(),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        jsonb_column("credentials"),
        jsonb_column("config"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_integrations_tenant", ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "provider", "type", name="uq_integrations_tenant_provider_type"),
    )

    indexes = {
        "idx_users_tenant_id": ("users", ["tenant_id"]),
        "idx_agents_tenant_id": ("agents", ["tenant_id"]),
        "idx_customers_tenant_id": ("customers", ["tenant_id"]),
        "idx_products_tenant_id": ("products", ["tenant_id"]),
        "idx_conversations_tenant_id": ("conversations", ["tenant_id"]),
        "idx_conversations_customer_id": ("conversations", ["customer_id"]),
        "idx_messages_conversation_id": ("messages", ["conversation_id"]),
        "idx_calls_tenant_id": ("calls", ["tenant_id"]),
        "idx_orders_tenant_id": ("orders", ["tenant_id"]),
        "idx_orders_customer_id": ("orders", ["customer_id"]),
        "idx_order_items_order_id": ("order_items", ["order_id"]),
        "idx_knowledge_bases_tenant_id": ("knowledge_bases", ["tenant_id"]),
        "idx_knowledge_documents_knowledge_base_id": ("knowledge_documents", ["knowledge_base_id"]),
        "idx_knowledge_chunks_document_id": ("knowledge_chunks", ["document_id"]),
        "idx_knowledge_chunks_tenant_id": ("knowledge_chunks", ["tenant_id"]),
        "idx_integrations_tenant_id": ("integrations", ["tenant_id"]),
    }
    for name, (table, columns) in indexes.items():
        op.create_index(name, table, columns)


def downgrade() -> None:
    for name, table in (
        ("idx_integrations_tenant_id", "integrations"),
        ("idx_knowledge_chunks_tenant_id", "knowledge_chunks"),
        ("idx_knowledge_chunks_document_id", "knowledge_chunks"),
        ("idx_knowledge_documents_knowledge_base_id", "knowledge_documents"),
        ("idx_knowledge_bases_tenant_id", "knowledge_bases"),
        ("idx_order_items_order_id", "order_items"),
        ("idx_orders_customer_id", "orders"),
        ("idx_orders_tenant_id", "orders"),
        ("idx_calls_tenant_id", "calls"),
        ("idx_messages_conversation_id", "messages"),
        ("idx_conversations_customer_id", "conversations"),
        ("idx_conversations_tenant_id", "conversations"),
        ("idx_products_tenant_id", "products"),
        ("idx_customers_tenant_id", "customers"),
        ("idx_agents_tenant_id", "agents"),
        ("idx_users_tenant_id", "users"),
    ):
        op.drop_index(name, table_name=table)
    for table in ("integrations", "knowledge_chunks", "knowledge_documents", "knowledge_bases", "order_items", "orders", "calls", "messages", "conversations", "product_variants", "products", "customers", "agent_tools", "agents", "users"):
        op.drop_table(table)
