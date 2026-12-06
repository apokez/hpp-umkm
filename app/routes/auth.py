from datetime import datetime, timedelta
import re

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    current_app
)

from flask_login import (
    current_user,
    login_user,
    logout_user
)

from sqlalchemy import or_, func
from sqlalchemy.exc import IntegrityError

from werkzeug.security import generate_password_hash

from app.extensions import db

from app.models.user import User
from app.models.pending_registration import PendingRegistration
from app.models.email_verification import EmailVerification

from app.services.otp_service import (
    generate_otp,
    hash_otp
)

from app.services.email_service import send_otp_email


# ==========================================
# AUTH BLUEPRINT
# ==========================================

auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth"
)


# ==========================================
# VALIDASI URL REDIRECT
# ==========================================

def is_safe_url(target):

    if not target:
        return False

    from urllib.parse import urlparse, urljoin

    ref_url = urlparse(request.host_url)

    test_url = urlparse(
        urljoin(request.host_url, target)
    )

    return (
        test_url.scheme in ("http", "https")
        and test_url.netloc == ref_url.netloc
    )


# ==========================================
# HELPER: HALAMAN LOGIN
# ==========================================

def render_login():

    return render_template(
        "auth/login.html"
    )


# ==========================================
# HELPER: HALAMAN REGISTER
# ==========================================

def render_register():

    return render_template(
        "auth/register.html"
    )


# ==========================================
# HELPER: MEMBERSIHKAN PENDAFTARAN KEDALUWARSA
# ==========================================
def cleanup_expired_registrations():

    now = datetime.utcnow()

    expired_list = PendingRegistration.query.filter(
        PendingRegistration.expires_at <= now
    ).all()

    if not expired_list:
        return

    for pending in expired_list:

        EmailVerification.query.filter_by(
            pending_registration_id=pending.id
        ).delete(
            synchronize_session=False
        )

        db.session.delete(pending)

    db.session.commit()
# ==========================================
# HALAMAN LOGIN
# ==========================================

@auth_bp.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    if current_user.is_authenticated:

        return redirect(
            url_for("dashboard.index")
        )

    if request.method == "POST":

        identitas = request.form.get(
            "identitas",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        remember = (
            request.form.get("remember") == "on"
        )

        if not identitas or not password:

            flash(
                "Username/email dan password wajib diisi.",
                "warning"
            )

            return render_login()

        # ==================================
        # CARI USERNAME ATAU EMAIL
        # ==================================

        user = User.query.filter(
            or_(
                func.lower(User.username) == identitas,
                func.lower(User.email) == identitas
            )
        ).first()

        # ==================================
        # VERIFIKASI PASSWORD
        # ==================================

        if (
            user is None
            or not user.check_password(password)
        ):

            flash(
                "Username/email atau password salah.",
                "danger"
            )

            return render_login()

        # ==================================
        # STATUS AKUN
        # ==================================

        if not user.is_active:

            flash(
                "Akun kamu sedang tidak aktif.",
                "danger"
            )

            return render_login()

        # ==================================
        # STATUS EMAIL
        # ==================================

        if not user.email_verified:

            flash(
                "Email akun belum terverifikasi. Silakan selesaikan verifikasi email terlebih dahulu.",
                "warning"
            )

            return render_login()

        # ==================================
        # LOGIN BERHASIL
        # ==================================

        login_user(
            user,
            remember=remember
        )

        flash(
            f"Selamat datang kembali, {user.nama_lengkap}!",
            "success"
        )

        next_page = (
            request.args.get("next")
            or request.form.get("next")
        )

        if is_safe_url(next_page):

            return redirect(next_page)

        return redirect(
            url_for("dashboard.index")
        )

    return render_login()


# ==========================================
# HALAMAN REGISTER
# ==========================================

@auth_bp.route(
    "/register",
    methods=["GET", "POST"]
)
def register():

    if current_user.is_authenticated:

        return redirect(
            url_for("dashboard.index")
        )

    if request.method == "POST":

        # ==================================
        # AMBIL DATA FORM
        # ==================================

        nama_lengkap = request.form.get(
            "nama_lengkap",
            ""
        ).strip()

        nama_usaha = request.form.get(
            "nama_usaha",
            ""
        ).strip()

        username = request.form.get(
            "username",
            ""
        ).strip().lower()

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        konfirmasi_password = request.form.get(
            "konfirmasi_password",
            ""
        )

        # ==================================
        # VALIDASI FIELD WAJIB
        # ==================================

        if not all([
            nama_lengkap,
            username,
            email,
            password,
            konfirmasi_password
        ]):

            flash(
                "Semua data wajib diisi, termasuk alamat email.",
                "warning"
            )

            return render_register()

        # ==================================
        # VALIDASI NAMA LENGKAP
        # ==================================

        if len(nama_lengkap) > 100:

            flash(
                "Nama lengkap maksimal 100 karakter.",
                "warning"
            )

            return render_register()

        # ==================================
        # VALIDASI NAMA USAHA
        # ==================================

        if len(nama_usaha) > 150:

            flash(
                "Nama usaha maksimal 150 karakter.",
                "warning"
            )

            return render_register()

        # ==================================
        # VALIDASI USERNAME
        # ==================================

        if not re.fullmatch(
            r"[a-zA-Z0-9_.-]{3,50}",
            username
        ):

            flash(
                "Username harus 3-50 karakter dan hanya boleh menggunakan huruf, angka, titik, garis bawah, atau tanda hubung.",
                "warning"
            )

            return render_register()

        # ==================================
        # VALIDASI EMAIL
        # ==================================

        if (
            len(email) > 120
            or not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                email
            )
        ):

            flash(
                "Format email tidak valid.",
                "warning"
            )

            return render_register()

        # ==================================
        # VALIDASI PASSWORD
        # ==================================

        if len(password) < 8:

            flash(
                "Password minimal terdiri dari 8 karakter.",
                "warning"
            )

            return render_register()

        if len(password) > 128:

            flash(
                "Password maksimal 128 karakter.",
                "warning"
            )

            return render_register()

        if password != konfirmasi_password:

            flash(
                "Konfirmasi password tidak cocok.",
                "warning"
            )

            return render_register()

        try:

            # ==================================
            # BERSIHKAN REGISTRASI KEDALUWARSA
            # ==================================

            cleanup_expired_registrations()

            # ==================================
            # CEK USERNAME SUDAH DIGUNAKAN
            # ==================================

            username_ada = User.query.filter(
                func.lower(User.username) == username
            ).first()

            if username_ada:

                raise ValueError(
                    "Username sudah digunakan. Silakan pilih username lain."
                )

            # ==================================
            # CEK EMAIL SUDAH DIGUNAKAN
            # ==================================

            email_ada = User.query.filter(
                func.lower(User.email) == email
            ).first()

            if email_ada:

                raise ValueError(
                    "Email sudah terdaftar. Silakan gunakan email lain."
                )

            # ==================================
            # CEK PENDAFTARAN SEMENTARA
            # ==================================

            pending_username = PendingRegistration.query.filter(
                func.lower(PendingRegistration.username) == username
            ).first()

            pending_email = PendingRegistration.query.filter(
                func.lower(PendingRegistration.email) == email
            ).first()

            if pending_username or pending_email:

                if (
                    pending_username
                    and pending_email
                    and pending_username.id == pending_email.id
                ):

                    session["pending_registration_id"] = (
                        pending_username.id
                    )

                    flash(
                        "Pendaftaran dengan data tersebut masih menunggu verifikasi email.",
                        "info"
                    )

                    return redirect(
                        url_for(
                            "email_verification.verify_registration"
                        )
                    )

                raise ValueError(
                    "Username atau email sedang digunakan oleh pendaftaran yang belum selesai."
                )

            # ==================================
            # BUAT PENDAFTARAN SEMENTARA
            # ==================================

            now = datetime.utcnow()

            pending = PendingRegistration(

                nama_lengkap=nama_lengkap,

                nama_usaha=nama_usaha or None,

                username=username,

                email=email,

                password_hash=generate_password_hash(
                    password
                ),

                expires_at=now + timedelta(
                    seconds=current_app.config[
                        "PENDING_REGISTRATION_EXPIRES_SECONDS"
                    ]
                )

            )

            db.session.add(pending)

            db.session.flush()

            # ==================================
            # BUAT OTP
            # ==================================

            code = generate_otp()

            verification = EmailVerification(

                pending_registration_id=pending.id,

                user_id=None,

                purpose="register",

                email=email,

                otp_hash=hash_otp(
                    code,
                    "register",
                    email
                ),

                expires_at=now + timedelta(
                    seconds=current_app.config[
                        "OTP_EXPIRES_SECONDS"
                    ]
                ),

                resend_available_at=now + timedelta(
                    seconds=current_app.config[
                        "OTP_RESEND_SECONDS"
                    ]
                ),

                attempts=0

            )

            db.session.add(verification)

            db.session.commit()

            # Simpan ID pendaftaran di sesi browser
            session["pending_registration_id"] = pending.id

            # ==================================
            # KIRIM EMAIL OTP
            # ==================================

            try:

                send_otp_email(
                    email,
                    code,
                    "register"
                )

            except Exception:

                current_app.logger.exception(
                    "Gagal mengirim OTP registrasi."
                )

                verification.consumed_at = datetime.utcnow()

                db.session.commit()

                flash(
                    "Data pendaftaran sudah disiapkan, tetapi email verifikasi gagal dikirim. Periksa konfigurasi SMTP lalu coba kirim ulang kode setelah masa tunggu.",
                    "warning"
                )

                return redirect(
                    url_for(
                        "email_verification.verify_registration"
                    )
                )

            flash(
                "Kode verifikasi telah dikirim ke email kamu. Periksa kotak masuk atau folder spam.",
                "success"
            )

            return redirect(
                url_for(
                    "email_verification.verify_registration"
                )
            )

        except ValueError as e:

            db.session.rollback()

            flash(
                str(e),
                "warning"
            )

            return render_register()

        except IntegrityError:

            db.session.rollback()

            flash(
                "Username atau email sudah digunakan. Silakan periksa kembali.",
                "danger"
            )

            return render_register()

    return render_register()


# ==========================================
# LOGOUT
# ==========================================

@auth_bp.route(
    "/logout",
    methods=["POST"]
)
def logout():

    if current_user.is_authenticated:

        logout_user()

    flash(
        "Kamu berhasil keluar dari akun.",
        "success"
    )

    return redirect(
        url_for("main.index")
    )