"""Scope curator and board sections to projects and track chat deletions

Revision ID: f02f47ac9e69
Revises: ae1a2b6f53db
Create Date: 2026-12-13 16:29:27.945541

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f02f47ac9e69'
down_revision = 'ae1a2b6f53db'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('chats', schema=None) as batch_op:
        batch_op.add_column(sa.Column('deletion_version', sa.Integer(), server_default='0', nullable=False))

    with op.batch_alter_table('columns', schema=None) as batch_op:
        batch_op.add_column(sa.Column('project_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_columns_project_id'), ['project_id'], unique=False)
        batch_op.create_foreign_key(batch_op.f('fk_columns_project_id_projects'), 'projects', ['project_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('projects', schema=None) as batch_op:
        batch_op.add_column(sa.Column('curator_id', sa.Integer(), nullable=True))
        batch_op.create_unique_constraint(batch_op.f('uq_projects_curator_id'), ['curator_id'])
        batch_op.create_foreign_key(batch_op.f('fk_projects_curator_id_users'), 'users', ['curator_id'], ['id'], ondelete='SET NULL')



def downgrade():
    with op.batch_alter_table('projects', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_projects_curator_id_users'), type_='foreignkey')
        batch_op.drop_constraint(batch_op.f('uq_projects_curator_id'), type_='unique')
        batch_op.drop_column('curator_id')

    with op.batch_alter_table('columns', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_columns_project_id_projects'), type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_columns_project_id'))
        batch_op.drop_column('project_id')

    with op.batch_alter_table('chats', schema=None) as batch_op:
        batch_op.drop_column('deletion_version')
