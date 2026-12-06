
"""Persiapan sistem multi user

Revision ID: 5f020d13b2f5
Revises: ac9f79acd83f
Create Date: 2026-12-03 23:05:52.056675

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


# Revision identifiers
revision = '5f020d13b2f5'
down_revision = 'ac9f79acd83f'
branch_labels = None
depends_on = None


def upgrade():

    # ==========================================
    # BAHAN BAKU
    # ==========================================

    with op.batch_alter_table('bahan_baku', schema=None) as batch_op:

        batch_op.add_column(
            sa.Column(
                'user_id',
                sa.Integer(),
                nullable=False
            )
        )

        # Hapus unique index kode lama
        batch_op.drop_index(
            batch_op.f('kode')
        )

        # Index user_id
        batch_op.create_index(
            batch_op.f('ix_bahan_baku_user_id'),
            ['user_id'],
            unique=False
        )

        # Kode unik per pengguna
        batch_op.create_unique_constraint(
            'uq_bahan_baku_user_kode',
            ['user_id', 'kode']
        )

        # Foreign key dengan nama eksplisit
        batch_op.create_foreign_key(
            'fk_bahan_baku_user_id_users',
            'users',
            ['user_id'],
            ['id']
        )

    # ==========================================
    # PEMBELIAN
    # ==========================================

    with op.batch_alter_table('pembelian', schema=None) as batch_op:

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=False
        )

        # Hapus unique index nomor pembelian lama
        batch_op.drop_index(
            batch_op.f('nomor_pembelian')
        )

        # Index user_id
        batch_op.create_index(
            batch_op.f('ix_pembelian_user_id'),
            ['user_id'],
            unique=False
        )

        # Nomor pembelian unik per pengguna
        batch_op.create_unique_constraint(
            'uq_pembelian_user_nomor',
            ['user_id', 'nomor_pembelian']
        )

    # ==========================================
    # PENGELUARAN OPERASIONAL
    # ==========================================

    with op.batch_alter_table(
        'pengeluaran_operasional',
        schema=None
    ) as batch_op:

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=False
        )

        batch_op.create_index(
            batch_op.f('ix_pengeluaran_operasional_user_id'),
            ['user_id'],
            unique=False
        )

    # ==========================================
    # PENJUALAN
    # ==========================================

    with op.batch_alter_table('penjualan', schema=None) as batch_op:

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=False
        )

        # Hapus unique index nomor penjualan lama
        batch_op.drop_index(
            batch_op.f('nomor_penjualan')
        )

        # Index user_id
        batch_op.create_index(
            batch_op.f('ix_penjualan_user_id'),
            ['user_id'],
            unique=False
        )

        # Nomor penjualan unik per pengguna
        batch_op.create_unique_constraint(
            'uq_penjualan_user_nomor',
            ['user_id', 'nomor_penjualan']
        )

    # ==========================================
    # PRODUK
    # ==========================================

    with op.batch_alter_table('produk', schema=None) as batch_op:

        batch_op.add_column(
            sa.Column(
                'user_id',
                sa.Integer(),
                nullable=False
            )
        )

        # Hapus unique index kode lama
        batch_op.drop_index(
            batch_op.f('kode')
        )

        # Index user_id
        batch_op.create_index(
            batch_op.f('ix_produk_user_id'),
            ['user_id'],
            unique=False
        )

        # Kode produk unik per pengguna
        batch_op.create_unique_constraint(
            'uq_produk_user_kode',
            ['user_id', 'kode']
        )

        # Foreign key dengan nama eksplisit
        batch_op.create_foreign_key(
            'fk_produk_user_id_users',
            'users',
            ['user_id'],
            ['id']
        )

    # ==========================================
    # PRODUKSI
    # ==========================================

    with op.batch_alter_table('produksi', schema=None) as batch_op:

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=False
        )

        # Hapus unique index nomor produksi lama
        batch_op.drop_index(
            batch_op.f('nomor_produksi')
        )

        # Index user_id
        batch_op.create_index(
            batch_op.f('ix_produksi_user_id'),
            ['user_id'],
            unique=False
        )

        # Nomor produksi unik per pengguna
        batch_op.create_unique_constraint(
            'uq_produksi_user_nomor',
            ['user_id', 'nomor_produksi']
        )

    # ==========================================
    # USERS
    # ==========================================

    with op.batch_alter_table('users', schema=None) as batch_op:

        batch_op.add_column(
            sa.Column(
                'nama_usaha',
                sa.String(length=150),
                nullable=True
            )
        )


def downgrade():

    # ==========================================
    # USERS
    # ==========================================

    with op.batch_alter_table('users', schema=None) as batch_op:

        batch_op.drop_column('nama_usaha')

    # ==========================================
    # PRODUKSI
    # ==========================================

    with op.batch_alter_table('produksi', schema=None) as batch_op:

        batch_op.drop_constraint(
            'uq_produksi_user_nomor',
            type_='unique'
        )

        batch_op.drop_index(
            batch_op.f('ix_produksi_user_id')
        )

        batch_op.create_index(
            batch_op.f('nomor_produksi'),
            ['nomor_produksi'],
            unique=True
        )

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=True
        )

    # ==========================================
    # PRODUK
    # ==========================================

    with op.batch_alter_table('produk', schema=None) as batch_op:

        batch_op.drop_constraint(
            'fk_produk_user_id_users',
            type_='foreignkey'
        )

        batch_op.drop_constraint(
            'uq_produk_user_kode',
            type_='unique'
        )

        batch_op.drop_index(
            batch_op.f('ix_produk_user_id')
        )

        batch_op.create_index(
            batch_op.f('kode'),
            ['kode'],
            unique=True
        )

        batch_op.drop_column('user_id')

    # ==========================================
    # PENJUALAN
    # ==========================================

    with op.batch_alter_table('penjualan', schema=None) as batch_op:

        batch_op.drop_constraint(
            'uq_penjualan_user_nomor',
            type_='unique'
        )

        batch_op.drop_index(
            batch_op.f('ix_penjualan_user_id')
        )

        batch_op.create_index(
            batch_op.f('nomor_penjualan'),
            ['nomor_penjualan'],
            unique=True
        )

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=True
        )

    # ==========================================
    # PENGELUARAN OPERASIONAL
    # ==========================================

    with op.batch_alter_table(
        'pengeluaran_operasional',
        schema=None
    ) as batch_op:

        batch_op.drop_index(
            batch_op.f('ix_pengeluaran_operasional_user_id')
        )

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=True
        )

    # ==========================================
    # PEMBELIAN
    # ==========================================

    with op.batch_alter_table('pembelian', schema=None) as batch_op:

        batch_op.drop_constraint(
            'uq_pembelian_user_nomor',
            type_='unique'
        )

        batch_op.drop_index(
            batch_op.f('ix_pembelian_user_id')
        )

        batch_op.create_index(
            batch_op.f('nomor_pembelian'),
            ['nomor_pembelian'],
            unique=True
        )

        batch_op.alter_column(
            'user_id',
            existing_type=mysql.INTEGER(display_width=11),
            nullable=True
        )

    # ==========================================
    # BAHAN BAKU
    # ==========================================

    with op.batch_alter_table('bahan_baku', schema=None) as batch_op:

        batch_op.drop_constraint(
            'fk_bahan_baku_user_id_users',
            type_='foreignkey'
        )

        batch_op.drop_constraint(
            'uq_bahan_baku_user_kode',
            type_='unique'
        )

        batch_op.drop_index(
            batch_op.f('ix_bahan_baku_user_id')
        )

        batch_op.create_index(
            batch_op.f('kode'),
            ['kode'],
            unique=True
        )

        batch_op.drop_column('user_id')
