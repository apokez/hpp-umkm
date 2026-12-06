
from app.extensions import db
from datetime import date


class Produksi(db.Model):

    __tablename__ = "produksi"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Pemilik transaksi produksi
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    nomor_produksi = db.Column(
        db.String(30),
        nullable=False
    )

    produk_id = db.Column(
        db.Integer,
        db.ForeignKey("produk.id"),
        nullable=False
    )

    tanggal = db.Column(
        db.Date,
        default=date.today,
        nullable=False
    )

    jumlah_hasil = db.Column(
        db.Numeric(14, 3),
        nullable=False
    )

    total_biaya_bahan = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    total_biaya_tenaga_kerja = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    total_biaya_overhead = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    total_biaya_produksi = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    hpp_per_unit = db.Column(
        db.Numeric(15, 2),
        default=0,
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="selesai",
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    # Relasi pengguna
    user = db.relationship(
        "User",
        back_populates="produksi"
    )

    # Relasi produk
    produk = db.relationship(
        "Produk",
        back_populates="produksi"
    )

    # Relasi detail bahan baku
    detail_bahan = db.relationship(
        "DetailProduksi",
        back_populates="produksi",
        cascade="all, delete-orphan"
    )

    # Relasi biaya produksi
    biaya = db.relationship(
        "BiayaProduksi",
        back_populates="produksi",
        cascade="all, delete-orphan"
    )

    # Nomor produksi unik per pengguna
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "nomor_produksi",
            name="uq_produksi_user_nomor"
        ),
    )


class DetailProduksi(db.Model):

    __tablename__ = "detail_produksi"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    produksi_id = db.Column(
        db.Integer,
        db.ForeignKey("produksi.id"),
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

    # Harga bahan per satuan dasar ketika produksi dilakukan
    harga_per_satuan_dasar = db.Column(
        db.Numeric(15, 6),
        nullable=False
    )

    # Snapshot biaya bahan ketika produksi dilakukan
    subtotal = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    # Relasi produksi
    produksi = db.relationship(
        "Produksi",
        back_populates="detail_bahan"
    )

    # Relasi bahan baku
    bahan_baku = db.relationship(
        "BahanBaku",
        back_populates="detail_produksi"
    )


class BiayaProduksi(db.Model):

    __tablename__ = "biaya_produksi"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    produksi_id = db.Column(
        db.Integer,
        db.ForeignKey("produksi.id"),
        nullable=False
    )

    jenis_biaya = db.Column(
        db.String(30),
        nullable=False
    )

    keterangan = db.Column(
        db.String(150),
        nullable=True
    )

    nominal = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    # Relasi produksi
    produksi = db.relationship(
        "Produksi",
        back_populates="biaya"
    )
