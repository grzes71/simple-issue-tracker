"""Add projects with allowed tags; issues.project_id

Revision ID: 0004_add_projects
Revises: 0003_polish_issue_type_names
Create Date: 2026-12-21 15:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0004_add_projects'
down_revision: Union[str, None] = '0003_polish_issue_type_names'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'projects',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_projects_name'), 'projects', ['name'], unique=True)

    op.create_table(
        'project_tags',
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('tag_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tag_id'], ['tags.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('project_id', 'tag_id'),
    )

    with op.batch_alter_table('issues') as batch:
        batch.add_column(sa.Column('project_id', sa.Integer(), nullable=True))
        batch.create_index(batch.f('ix_issues_project_id'), ['project_id'])
        batch.create_foreign_key('fk_issues_project_id', 'projects', ['project_id'], ['id'], ondelete='RESTRICT')


def downgrade() -> None:
    with op.batch_alter_table('issues') as batch:
        batch.drop_constraint('fk_issues_project_id', type_='foreignkey')
        batch.drop_index(batch.f('ix_issues_project_id'))
        batch.drop_column('project_id')
    op.drop_table('project_tags')
    op.drop_index(op.f('ix_projects_name'), table_name='projects')
    op.drop_table('projects')
