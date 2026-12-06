
from flask_login import UserMixin
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from app.extensions import db


class User(UserMixin, db.Model):

    __tablename__ = "users"

    # ======================================
    # IDENTITAS PENGGUNA
    # ======================================

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    nama_lengkap = db.Column(
        db.String(100),
        nullable=False
    )

    nama_usaha = db.Column(
        db.String(150),
        nullable=True
    )

    username = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=True
    )

    # ======================================
    # STATUS VERIFIKASI EMAIL
    # ======================================

    email_verified = db.Column(
        db.Boolean,
        default=True,
        server_default="1",
        nullable=False
    )

    # ======================================
    # AUTENTIKASI
    # ======================================

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    # ======================================
    # HAK AKSES
    # ======================================

    role = db.Column(
        db.String(20),
        default="pemilik",
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    # ======================================
    # WAKTU PEMBUATAN
    # ======================================

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    # ======================================
    # RELASI DATA PENGGUNA
    # ======================================

    bahan_baku = db.relationship(
        "BahanBaku",
        back_populates="user"
    )

    pembelian = db.relationship(
        "Pembelian",
        back_populates="user"
    )

    produk = db.relationship(
        "Produk",
        back_populates="user"
    )

    produksi = db.relationship(
        "Produksi",
        back_populates="user"
    )

    penjualan = db.relationship(
        "Penjualan",
        back_populates="user"
    )

    pengeluaran = db.relationship(
        "PengeluaranOperasional",
        back_populates="user"
    )

    # ======================================
    # PASSWORD HASHING
    # ======================================

    def set_password(self, password):

        self.password_hash = generate_password_hash(
            password
        )

    # ======================================
    # MEMERIKSA PASSWORD
    # ======================================

    def check_password(self, password):

        return check_password_hash(
            self.password_hash,
            password
        )

    # ======================================
    # FLASK LOGIN
    # ======================================

    def get_id(self):

        return str(self.id)

    # ======================================
    # REPRESENTASI OBJECT
    # ======================================

    def __repr__(self):

        return f"<User {self.username}>"
