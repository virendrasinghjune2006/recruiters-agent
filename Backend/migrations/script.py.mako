"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

Guidance (see Docs/operations/database-migrations.md):
- Prefer ADDITIVE migrations (add table/column/index) for release paths.
- Never ship destructive changes (drop/alter-shrink) without a written
  rollback and a backup step in the runbook.
"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}
${"import postgresql" if "postgresql" in imports else ""}

# revision identifiers, used by Alembic.
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
