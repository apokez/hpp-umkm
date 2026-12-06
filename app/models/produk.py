
from app.extensions import db


class Produk(db.Model):

    __tablename__ = "produk"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Pemilik produk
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

    satuan_produk = db.Column(
        db.String(20),
        default="pcs",
        nullable=False
    )

    harga_jual = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    # Stok produk siap jual
    stok = db.Column(
        db.Numeric(14, 3),
        default=0,
        nullable=False
    )

    # HPP rata-rata persediaan produk jadi
    hpp_rata_rata = db.Column(
        db.Numeric(15, 2),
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
        back_populates="produk"
    )

    # Relasi produksi
    produksi = db.relationship(
        "Produksi",
        back_populates="produk"
    )

    # Relasi penjualan
    detail_penjualan = db.relationship(
        "DetailPenjualan",
        back_populates="produk"
    )

    # Kode produk unik per pengguna
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "kode",
            name="uq_produk_user_kode"
        ),
    )

    def __repr__(self):
        return f"<Produk {self.nama}>"
