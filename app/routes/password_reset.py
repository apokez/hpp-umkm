
from datetime import datetime, timedelta
import math
import re
import time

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

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db

from app.models.user import User
from app.models.email_verification import EmailVerification

from app.services.otp_service import (
    generate_otp,
    hash_otp,
    verify_otp
)

from app.services.email_service import send_otp_email


# BLUEPRINT

password_reset_bp = Blueprint(
    "password_reset",
    __name__,
    url_prefix="/password"
)


# KONSTANTA SESSION

SESSION_OTP_ID = "password_reset_otp_id"
SESSION_EMAIL = "password_reset_email"

SESSION_VERIFIED_ID = "password_reset_verified_id"
SESSION_VERIFIED_UNTIL = "password_reset_verified_until"

RESET_AUTHORIZATION_SECONDS = 600


# HELPER: HAPUS SESSION RESET PASSWORD

def clear_password_reset_session():

    session.pop(SESSION_OTP_ID, None)
    session.pop(SESSION_EMAIL, None)
    session.pop(SESSION_VERIFIED_ID, None)
    session.pop(SESSION_VERIFIED_UNTIL, None)


# HELPER: AMBIL OTP RESET PASSWORD

def get_reset_verification():

    verification_id = session.get(
        SESSION_OTP_ID
    )

    if not verification_id:
        return None

    return EmailVerification.query.filter_by(
        id=verification_id,
        purpose="reset_password"
    ).first()


# HELPER: OTP RESET PASSWORD TERBARU

def get_latest_reset_verification(user_id):

    return (
        EmailVerification.query
        .filter_by(
            user_id=user_id,
            purpose="reset_password"
        )
        .order_by(
            EmailVerification.id.desc()
        )
        .first()
    )


# HELPER: RENDER HALAMAN VERIFIKASI OTP

def render_reset_verification(email):

    return render_template(
        "auth/verify_email.html",

        email=email,

        title="Verifikasi Reset Password",

        description=(
            "Jika alamat email terdaftar, kode enam digit "
            "akan dikirimkan untuk membantu mengatur ulang "
            "password akun kamu."
        ),

        verify_action=url_for(
            "password_reset.verify_password_reset"
        ),

        resend_action=url_for(
            "password_reset.resend_password_reset"
        ),

        back_url=url_for(
            "password_reset.forgot_password"
        ),

        back_text="Kembali ke halaman lupa password"
    )


# 1. LUPA PASSWORD

@password_reset_bp.route(
    "/lupa-password",
    methods=["GET", "POST"]
)
def forgot_password():

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        # VALIDASI EMAIL

        if not email:

            flash(
                "Alamat email wajib diisi.",
                "danger"
            )

            return redirect(
                url_for("password_reset.forgot_password")
            )

        if (
            len(email) > 120
            or not re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                email
            )
        ):

            flash(
                "Format email tidak valid.",
                "danger"
            )

            return redirect(
                url_for("password_reset.forgot_password")
            )

        now = datetime.utcnow()

        # Bersihkan proses reset sebelumnya di browser ini.

        clear_password_reset_session()

        session[SESSION_EMAIL] = email

        # CARI AKUN BERDASARKAN EMAIL

        user = (
            User.query
            .filter(
                func.lower(User.email) == email,
                User.is_active.is_(True),
                User.email_verified.is_(True)
            )
            .first()
        )

        # JIKA EMAIL TERDAFTAR

        if user:

            latest = get_latest_reset_verification(
                user.id
            )

            # CEK JEDA PENGIRIMAN OTP

            if (
                latest
                and now < latest.resend_available_at
            ):

                remaining = math.ceil(
                    (
                        latest.resend_available_at - now
                    ).total_seconds()
                )

                session[SESSION_OTP_ID] = latest.id

                flash(
                    f"Jika email terdaftar, kode verifikasi akan dikirimkan. Silakan tunggu {remaining} detik sebelum meminta kode baru.",
                    "info"
                )

                return redirect(
                    url_for(
                        "password_reset.verify_password_reset"
                    )
                )

            # NONAKTIFKAN OTP RESET SEBELUMNYA

            EmailVerification.query.filter(
                EmailVerification.user_id == user.id,
                EmailVerification.purpose == "reset_password",
                EmailVerification.consumed_at.is_(None)
            ).update(
                {
                    "consumed_at": now
                },
                synchronize_session=False
            )

            # BUAT OTP BARU

            code = generate_otp()

            verification = EmailVerification(

                user_id=user.id,

                pending_registration_id=None,

                purpose="reset_password",

                email=email,

                otp_hash=hash_otp(
                    code,
                    "reset_password",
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

            session[SESSION_OTP_ID] = verification.id

            # KIRIM OTP MELALUI GMAIL

            try:

                send_otp_email(
                    email,
                    code,
                    "reset_password"
                )

            except Exception:

                current_app.logger.exception(
                    "Gagal mengirim OTP reset password."
                )

                verification.consumed_at = datetime.utcnow()

                db.session.commit()

                flash(
                    "Kode verifikasi gagal dikirim. Silakan coba kembali setelah beberapa saat.",
                    "danger"
                )

                return redirect(
                    url_for(
                        "password_reset.forgot_password"
                    )
                )

        # EMAIL TIDAK TERDAFTAR

        # Pesan yang ditampilkan tetap umum agar
        # keberadaan akun tidak mudah ditebak.

        flash(
            "Jika alamat email tersebut terdaftar, kode verifikasi akan dikirimkan.",
            "success"
        )

        return redirect(
            url_for(
                "password_reset.verify_password_reset"
            )
        )

    return render_template(
        "auth/forgot_password.html"
    )


# 2. VERIFIKASI OTP RESET PASSWORD

@password_reset_bp.route(
    "/verifikasi",
    methods=["GET", "POST"]
)
def verify_password_reset():

    email = session.get(
        SESSION_EMAIL
    )

    if not email:

        flash(
            "Silakan masukkan alamat email terlebih dahulu.",
            "warning"
        )

        return redirect(
            url_for("password_reset.forgot_password")
        )

    verification = get_reset_verification()

    # PROSES FORM OTP

    if request.method == "POST":

        if not verification:

            flash(
                "Kode tidak dapat diverifikasi. Silakan mulai kembali proses reset password.",
                "warning"
            )

            return render_reset_verification(email)

        now = datetime.utcnow()

        # CEK OTP SUDAH DIGUNAKAN

        if verification.consumed_at is not None:

            flash(
                "Kode verifikasi sudah tidak aktif. Silakan minta kode baru.",
                "warning"
            )

            return render_reset_verification(email)

        # CEK MASA BERLAKU

        if verification.expires_at <= now:

            verification.consumed_at = now

            db.session.commit()

            flash(
                "Kode verifikasi sudah kedaluwarsa. Silakan kirim ulang kode.",
                "warning"
            )

            return render_reset_verification(email)

        # CEK JUMLAH PERCOBAAN

        max_attempts = int(
            current_app.config["OTP_MAX_ATTEMPTS"]
        )

        if verification.attempts >= max_attempts:

            verification.consumed_at = now

            db.session.commit()

            flash(
                "Batas percobaan telah tercapai. Silakan kirim ulang kode.",
                "danger"
            )

            return render_reset_verification(email)

        # AMBIL KODE OTP

        code = request.form.get(
            "code",
            ""
        ).strip()

        verification.attempts += 1

        # PERIKSA KODE

        valid = verify_otp(
            code,
            verification.otp_hash,
            "reset_password",
            verification.email
        )

        if not valid:

            if verification.attempts >= max_attempts:

                verification.consumed_at = now

                flash(
                    "Kode salah dan batas percobaan telah habis. Silakan kirim ulang kode.",
                    "danger"
                )

            else:

                remaining = (
                    max_attempts - verification.attempts
                )

                flash(
                    f"Kode verifikasi salah. Sisa percobaan: {remaining} kali.",
                    "danger"
                )

            db.session.commit()

            return render_reset_verification(email)

        # OTP BERHASIL DIVERIFIKASI

        verification.consumed_at = now

        db.session.commit()

        # Simpan izin sementara untuk membuat password baru.
        # Izin hanya berlaku 10 menit.

        session[SESSION_VERIFIED_ID] = verification.id

        session[SESSION_VERIFIED_UNTIL] = (
            int(time.time()) + RESET_AUTHORIZATION_SECONDS
        )

        flash(
            "Kode verifikasi berhasil. Silakan buat password baru.",
            "success"
        )

        return redirect(
            url_for(
                "password_reset.set_new_password"
            )
        )

    return render_reset_verification(email)


# 3. KIRIM ULANG OTP RESET PASSWORD

@password_reset_bp.route(
    "/kirim-ulang",
    methods=["POST"]
)
def resend_password_reset():

    email = session.get(
        SESSION_EMAIL
    )

    verification = get_reset_verification()

    if not email or not verification:

        flash(
            "Silakan mulai kembali proses reset password.",
            "warning"
        )

        return redirect(
            url_for("password_reset.forgot_password")
        )

    now = datetime.utcnow()

    # CARI AKUN

    user = db.session.get(
        User,
        verification.user_id
    )

    if (
        not user
        or not user.is_active
        or not user.email_verified
        or user.email.lower() != email.lower()
    ):

        clear_password_reset_session()

        flash(
            "Permintaan tidak dapat diproses. Silakan mulai kembali.",
            "warning"
        )

        return redirect(
            url_for("password_reset.forgot_password")
        )


    if now < verification.resend_available_at:

        remaining = math.ceil(
            (
                verification.resend_available_at - now
            ).total_seconds()
        )

        flash(
            f"Silakan tunggu {remaining} detik sebelum meminta kode baru.",
            "warning"
        )

        return redirect(
            url_for(
                "password_reset.verify_password_reset"
            )
        )

    EmailVerification.query.filter(
        EmailVerification.user_id == user.id,
        EmailVerification.purpose == "reset_password",
        EmailVerification.consumed_at.is_(None)
    ).update(
        {
            "consumed_at": now
        },
        synchronize_session=False
    )

    code = generate_otp()

    new_verification = EmailVerification(

        user_id=user.id,

        pending_registration_id=None,

        purpose="reset_password",

        email=email,

        otp_hash=hash_otp(
            code,
            "reset_password",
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

    db.session.add(new_verification)
    db.session.commit()

    session[SESSION_OTP_ID] = new_verification.id

    try:

        send_otp_email(
            email,
            code,
            "reset_password"
        )

    except Exception:

        current_app.logger.exception(
            "Gagal mengirim ulang OTP reset password."
        )

        new_verification.consumed_at = datetime.utcnow()

        db.session.commit()

        flash(
            "Email gagal dikirim. Silakan coba kembali setelah masa tunggu.",
            "danger"
        )

        return redirect(
            url_for(
                "password_reset.verify_password_reset"
            )
        )

    flash(
        "Kode verifikasi baru berhasil dikirim ke email kamu.",
        "success"
    )

    return redirect(
        url_for(
            "password_reset.verify_password_reset"
        )
    )

@password_reset_bp.route(
    "/password-baru",
    methods=["GET", "POST"]
)
def set_new_password():

    verification_id = session.get(
        SESSION_VERIFIED_ID
    )

    verified_until = session.get(
        SESSION_VERIFIED_UNTIL
    )

    if (
        not verification_id
        or not verified_until
        or int(time.time()) > int(verified_until)
    ):

        clear_password_reset_session()

        flash(
            "Sesi reset password telah berakhir. Silakan meminta kode verifikasi kembali.",
            "warning"
        )

        return redirect(
            url_for("password_reset.forgot_password")
        )

    verification = db.session.get(
        EmailVerification,
        verification_id
    )

    if (
        not verification
        or verification.purpose != "reset_password"
        or verification.consumed_at is None
    ):

        clear_password_reset_session()

        flash(
            "Verifikasi tidak valid. Silakan mulai kembali.",
            "warning"
        )

        return redirect(
            url_for("password_reset.forgot_password")
        )

    user = db.session.get(
        User,
        verification.user_id
    )

    if (
        not user
        or not user.is_active
        or not user.email_verified
        or not user.email
        or user.email.lower() != verification.email.lower()
    ):

        clear_password_reset_session()

        flash(
            "Akun tidak dapat diproses. Silakan mulai kembali.",
            "warning"
        )

        return redirect(
            url_for("password_reset.forgot_password")
        )

    if request.method == "POST":

        password = request.form.get(
            "password",
            ""
        )

        konfirmasi_password = request.form.get(
            "konfirmasi_password",
            ""
        )

        if len(password) < 8:

            flash(
                "Password baru minimal harus 8 karakter.",
                "danger"
            )

            return render_template(
                "auth/reset_password.html"
            )

        if len(password) > 128:

            flash(
                "Password maksimal 128 karakter.",
                "danger"
            )

            return render_template(
                "auth/reset_password.html"
            )
        
        if password != konfirmasi_password:

            flash(
                "Konfirmasi password tidak cocok.",
                "danger"
            )

            return render_template(
                "auth/reset_password.html"
            )

        try:

            user.set_password(password)

            # Nonaktifkan permintaan reset password
            # lain yang belum digunakan.

            EmailVerification.query.filter(
                EmailVerification.user_id == user.id,
                EmailVerification.purpose == "reset_password",
                EmailVerification.consumed_at.is_(None)
            ).update(
                {
                    "consumed_at": datetime.utcnow()
                },
                synchronize_session=False
            )

            db.session.commit()

        except Exception:

            db.session.rollback()

            current_app.logger.exception(
                "Gagal menyimpan password baru."
            )

            flash(
                "Password gagal diperbarui. Silakan coba kembali.",
                "danger"
            )

            return render_template(
                "auth/reset_password.html"
            )

        clear_password_reset_session()

        flash(
            "Password berhasil diperbarui. Silakan login menggunakan password baru.",
            "success"
        )

        return redirect(
            url_for("auth.login")
        )

    return render_template(
        "auth/reset_password.html"
    )
