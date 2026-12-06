import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# ==========================================
# MEMBACA FILE ENV
# ==========================================

load_dotenv(
    dotenv_path=BASE_DIR / ".env",
    override=True
)

def env_bool(name, default=False):

    return os.getenv(
        name,
        str(default)
    ).lower() in ("1", "true", "yes", "on")


class Config:

    # ======================================
    # KONFIGURASI KEAMANAN
    # ======================================

    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "development-only-secret-key"
    )

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    SESSION_COOKIE_SECURE = env_bool(
        "SESSION_COOKIE_SECURE",
        False
    )

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE

    # ======================================
    # KONFIGURASI MYSQL
    # ======================================

    DB_HOST = os.getenv(
        "DB_HOST",
        "127.0.0.1"
    )

    DB_PORT = os.getenv(
        "DB_PORT",
        "3306"
    )

    DB_NAME = os.getenv(
        "DB_NAME",
        "hpp_umkm"
    )

    DB_USER = quote_plus(
        os.getenv("DB_USER", "root")
    )

    DB_PASSWORD = quote_plus(
        os.getenv("DB_PASSWORD", "")
    )

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True
    }

    # ======================================
    # KONFIGURASI EMAIL SMTP
    # ======================================

    MAIL_SERVER = os.getenv(
        "MAIL_SERVER",
        "smtp.gmail.com"
    )

    MAIL_PORT = int(
        os.getenv("MAIL_PORT", "587")
    )

    MAIL_USE_TLS = env_bool(
        "MAIL_USE_TLS",
        True
    )

    MAIL_USE_SSL = env_bool(
        "MAIL_USE_SSL",
        False
    )

    MAIL_USERNAME = os.getenv(
        "MAIL_USERNAME",
        ""
    )

    MAIL_PASSWORD = os.getenv(
        "MAIL_PASSWORD",
        ""
    )

    MAIL_DEFAULT_SENDER = os.getenv(
        "MAIL_DEFAULT_SENDER",
        MAIL_USERNAME
    )

    MAIL_TIMEOUT = int(
        os.getenv("MAIL_TIMEOUT", "20")
    )

    # ======================================
    # KONFIGURASI OTP
    # ======================================

    OTP_LENGTH = 6

    # Masa berlaku kode: 5 menit
    OTP_EXPIRES_SECONDS = 300

    # Maksimal percobaan memasukkan kode
    OTP_MAX_ATTEMPTS = 5

    # Jeda pengiriman ulang: 60 detik
    OTP_RESEND_SECONDS = 60

    # Masa berlaku pendaftaran sementara: 30 menit
    PENDING_REGISTRATION_EXPIRES_SECONDS = 1800
