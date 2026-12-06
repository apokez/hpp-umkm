
from app.extensions import db


class BahanBaku(db.Model):

    __tablename__ = "bahan_baku"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Pemilik bahan baku
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    kode = db.Column(
        db.String(30),
        nullable=True
    )

    nama = db.Column(
        db.String(120),
        nullable=False
    )

    kategori = db.Column(
        db.String(50),
        nullable=True
    )

    # Satuan dasar: g, ml, atau pcs
    satuan_dasar = db.Column(
        db.String(10),
        nullable=False
    )

    stok = db.Column(
        db.Numeric(14, 3),
        default=0,
        nullable=False
    )

    stok_minimum = db.Column(
        db.Numeric(14, 3),
        default=0,
        nullable=False
    )

    # Harga rata-rata per satuan dasar
    harga_rata_rata = db.Column(
        db.Numeric(15, 6),
        default=0,
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    updated_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
        onupdate=db.func.now()
    )

    # Relasi pengguna
    user = db.relationship(
        "User",
        back_populates="bahan_baku"
    )

    # Relasi pembelian
    detail_pembelian = db.relationship(
        "DetailPembelian",
        back_populates="bahan_baku"
    )

    # Relasi produksi
    detail_produksi = db.relationship(
        "DetailProduksi",
        back_populates="bahan_baku"
    )

    # Kode bahan unik untuk setiap pengguna
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "kode",
            name="uq_bahan_baku_user_kode"
        ),
    )

    def __repr__(self):
        return f"<BahanBaku {self.nama}>"
