
from app.extensions import db
from datetime import date


class Penjualan(db.Model):

    __tablename__ = "penjualan"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Pemilik transaksi
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    nomor_penjualan = db.Column(
        db.String(30),
        nullable=False
    )

    tanggal = db.Column(
        db.Date,
        default=date.today,
        nullable=False
    )

    nama_pelanggan = db.Column(
        db.String(120),
        nullable=True
    )

    metode_pembayaran = db.Column(
        db.String(30),
        default="tunai",
        nullable=False
    )

    status_pembayaran = db.Column(
        db.String(20),
        default="lunas",
        nullable=False
    )

    total_bruto = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    diskon_total = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    total_bersih = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    total_hpp = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    laba_kotor = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    catatan = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    # Relasi pengguna
    user = db.relationship(
        "User",
        back_populates="penjualan"
    )

    # Relasi detail penjualan
    details = db.relationship(
        "DetailPenjualan",
        back_populates="penjualan",
        cascade="all, delete-orphan"
    )

    # Nomor penjualan unik per pengguna
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "nomor_penjualan",
            name="uq_penjualan_user_nomor"
        ),
    )


class DetailPenjualan(db.Model):

    __tablename__ = "detail_penjualan"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    penjualan_id = db.Column(
        db.Integer,
        db.ForeignKey("penjualan.id"),
        nullable=False
    )

    produk_id = db.Column(
        db.Integer,
        db.ForeignKey("produk.id"),
        nullable=False
    )

    nama_produk = db.Column(
        db.String(120),
        nullable=False
    )

    jumlah = db.Column(
        db.Numeric(14, 3),
        nullable=False
    )

    harga_jual_satuan = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    diskon = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    subtotal = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    # Snapshot HPP ketika produk dijual
    hpp_per_unit = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    total_hpp = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    laba_kotor = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    # Relasi penjualan
    penjualan = db.relationship(
        "Penjualan",
        back_populates="details"
    )

    # Relasi produk
    produk = db.relationship(
        "Produk",
        back_populates="detail_penjualan"
    )
