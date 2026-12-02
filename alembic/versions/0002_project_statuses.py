"""Map legacy project statuses onto spec section 24.

Revision ID: 0002_project_statuses
Revises: 0001_initial
"""

from alembic import op

from projects.migrate import apply_status_migration

revision = "0002_project_statuses"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    apply_status_migration(op.get_bind())


def downgrade() -> None:
    # Legacy slugs are not restored. Verified and published were never invented by this migration.
    pass
