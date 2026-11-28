"""convert skill strings to digits

Revision ID: 242faf480906
Revises: a3e6c17d8218
Create Date: 2026-11-29 00:28:27.281662

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '242faf480906'
down_revision: Union[str, Sequence[str], None] = 'a3e6c17d8218'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        UPDATE profiles
        SET skill = CASE skill
            WHEN 'Новичок'     THEN '3'
            WHEN 'Средний' THEN '5'
            WHEN 'Продвинутый'     THEN '6'
            ELSE skill
        END
        WHERE skill IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("""
        UPDATE profiles
        SET skill = CASE skill
            WHEN '1' THEN 'beginner'
            WHEN '2' THEN 'intermediate'
            WHEN '3' THEN 'advanced'
            ELSE skill
        END
        WHERE skill IS NOT NULL
    """)
