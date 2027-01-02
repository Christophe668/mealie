"""Add bar bottle image.

Revision ID: c4e8a1f6d2b7
Revises: 7d2f4b8a9c13
Create Date: 2027-01-02 00:00:01

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "c4e8a1f6d2b7"
down_revision: str | None = "7d2f4b8a9c13"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None


def upgrade():
    with op.batch_alter_table("bar_bottles", schema=None) as batch_op:
        batch_op.add_column(sa.Column("image", sa.String(), nullable=True))


def downgrade():
    with op.batch_alter_table("bar_bottles", schema=None) as batch_op:
        batch_op.drop_column("image")
