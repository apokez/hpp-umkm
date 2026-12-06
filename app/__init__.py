
from flask import Flask, app
from datetime import date
from decimal import Decimal

from app.config import Config
from app.extensions import (
    db,
    migrate,
    login_manager
)


def create_app():

    app = Flask(__name__)

    # KONFIGURASI APLIKASI

    app.config.from_object(Config)

    # INISIALISASI DATABASE

    db.init_app(app)

    # Memuat seluruh model agar dikenali SQLAlchemy
    from app import models

    migrate.init_app(app, db)

    # INISIALISASI FLASK-LOGIN

    login_manager.init_app(app)

    # Halaman login untuk route yang dilindungi
    login_manager.login_view = "auth.login"

    login_manager.login_message = (
        "Silakan login terlebih dahulu untuk mengakses halaman tersebut."
    )

    login_manager.login_message_category = "warning"

    # Perlindungan sesi login
    login_manager.session_protection = "strong"

    # USER LOADER

    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):

        try:

            user_id = int(user_id)

            user = db.session.get(
                User,
                user_id
            )

            # Akun tidak ditemukan atau tidak aktif
            if user is None or not user.is_active:
                return None

            return user

        except (TypeError, ValueError):

            return None

    # TEMPLATE FILTER RUPIAH

    @app.template_filter("rupiah")
    def format_rupiah(value):

        try:

            nominal = Decimal(
                str(value or 0)
            )

        except Exception:

            nominal = Decimal("0")

        return (
            "Rp "
            + f"{nominal:,.0f}".replace(",", ".")
        )

    # TEMPLATE FILTER RUPIAH PER SATUAN

    @app.template_filter("rupiah_satuan")
    def format_rupiah_satuan(
        value,
        satuan_dasar
    ):

        try:

            nominal = Decimal(
                str(value or 0)
            )

        except Exception:

            nominal = Decimal("0")

        satuan = (
            satuan_dasar or ""
        ).lower()

        if satuan == "g":

            nominal *= Decimal("1000")

            label_satuan = "kg"

        elif satuan == "ml":

            nominal *= Decimal("1000")

            label_satuan = "liter"

        elif satuan == "pcs":

            label_satuan = "pcs"

        else:

            label_satuan = satuan or "unit"

        nominal_format = (
            f"{nominal:,.0f}".replace(",", ".")
        )

        return (
            f"Rp {nominal_format} / {label_satuan}"
        )

    # TEMPLATE FILTER ANGKA

    @app.template_filter("angka")
    def format_angka(value):

        try:

            nominal = Decimal(
                str(value or 0)
            )

        except Exception:

            nominal = Decimal("0")

        hasil = f"{nominal:,.3f}"

        hasil = hasil.rstrip("0").rstrip(".")

        hasil = hasil.replace(",", "#")

        hasil = hasil.replace(".", ",")

        hasil = hasil.replace("#", ".")

        return hasil

    # GLOBAL TEMPLATE DATA

    @app.context_processor
    def inject_global_data():

        return {
            "current_year": date.today().year
        }

    # IMPORT BLUEPRINT
    from app import models
    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.bahan_baku import bahan_baku_bp
    from app.routes.pembelian import pembelian_bp
    from app.routes.produk import produk_bp
    from app.routes.produksi import produksi_bp
    from app.routes.penjualan import penjualan_bp
    from app.routes.pengeluaran import pengeluaran_bp
    from app.routes.laporan import laporan_bp
    from app.routes.profile import profile_bp
    from app.routes.email_verification import email_verification_bp
    from app.models.pending_registration import PendingRegistration
    from app.models.email_verification import EmailVerification

    # REGISTER BLUEPRINT
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(email_verification_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(bahan_baku_bp)
    app.register_blueprint(pembelian_bp)
    app.register_blueprint(produk_bp)
    app.register_blueprint(produksi_bp)
    app.register_blueprint(penjualan_bp)
    app.register_blueprint(pengeluaran_bp)
    app.register_blueprint(laporan_bp)
    app.register_blueprint(profile_bp)

    return app
