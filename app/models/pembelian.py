
from app.extensions import db
from datetime import date


class Pembelian(db.Model):

    __tablename__ = "pembelian"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    nomor_pembelian = db.Column(
        db.String(30),
        nullable=False
    )

    tanggal = db.Column(
        db.Date,
        default=date.today,
        nullable=False
    )

    supplier = db.Column(
        db.String(120),
        nullable=True
    )

    status_pembayaran = db.Column(
        db.String(20),
        default="lunas",
        nullable=False
    )

    metode_pembayaran = db.Column(
        db.String(30),
        default="tunai",
        nullable=False
    )

    total = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    catatan = db.Column(
        db.Text,
        nullable=True
    )

    # Pemilik transaksi
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    # Relasi pengguna
    user = db.relationship(
        "User",
        back_populates="pembelian"
    )

    # Relasi detail pembelian
    details = db.relationship(
        "DetailPembelian",
        back_populates="pembelian",
        cascade="all, delete-orphan"
    )

    # Nomor pembelian unik per pengguna
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "nomor_pembelian",
            name="uq_pembelian_user_nomor"
        ),
    )


class DetailPembelian(db.Model):

    __tablename__ = "detail_pembelian"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    pembelian_id = db.Column(
        db.Integer,
        db.ForeignKey("pembelian.id"),
        nullable=False
    )

    bahan_baku_id = db.Column(
        db.Integer,
        db.ForeignKey("bahan_baku.id"),
        nullable=False
    )

    nama_bahan = db.Column(
        db.String(120),
        nullable=False
    )

    jumlah_input = db.Column(
        db.Numeric(14, 3),
        nullable=False
    )

    satuan_input = db.Column(
        db.String(10),
        nullable=False
    )

    faktor_konversi = db.Column(
        db.Numeric(14, 6),
        nullable=False
    )

    jumlah_dasar = db.Column(
        db.Numeric(14, 3),
        nullable=False
    )

    harga_per_satuan = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    subtotal = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    # Relasi
    pembelian = db.relationship(
        "Pembelian",
        back_populates="details"
    )

    bahan_baku = db.relationship(
        "BahanBaku",
        back_populates="detail_pembelian"
    )
