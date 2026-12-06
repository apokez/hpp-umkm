
from datetime import datetime, timedelta
import math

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
    login_required
)

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db

from app.models.user import User
from app.models.pending_registration import PendingRegistration
from app.models.email_verification import EmailVerification

from app.services.otp_service import (
    generate_otp,
    hash_otp,
    verify_otp
)

from app.services.email_service import send_otp_email


# ==========================================
# BLUEPRINT
# ==========================================

email_verification_bp = Blueprint(
    "email_verification",
    __name__,
    url_prefix="/verifikasi-email"
)


# ==========================================
# HELPER: REGISTRASI SEMENTARA
# ==========================================

def get_pending_registration():

    pending_id = session.get(
        "pending_registration_id"
    )

    if not pending_id:
        return None

    return PendingRegistration.query.filter_by(
        id=pending_id
    ).first()


# ==========================================
# HELPER: OTP REGISTRASI TERBARU
# ==========================================

def get_latest_registration_otp(pending_id):

    return (
        EmailVerification.query
        .filter_by(
            pending_registration_id=pending_id,
            purpose="register"
        )
        .order_by(
            EmailVerification.id.desc()
        )
        .first()
    )


# ==========================================
# HELPER: OTP PERUBAHAN EMAIL TERBARU
# ==========================================

def get_latest_change_email_otp(user_id):

    return (
        EmailVerification.query
        .filter_by(
            user_id=user_id,
            purpose="change_email"
        )
        .order_by(
            EmailVerification.id.desc()
        )
        .first()
    )


# ==========================================
# HELPER: HALAMAN VERIFIKASI REGISTRASI
# ==========================================

def render_registration_verification(pending):

    return render_template(
        "auth/verify_email.html",

        email=pending.email,

        title="Verifikasi Email",

        description=(
            "Masukkan kode enam digit yang telah kami kirim "
            "ke alamat email kamu."
        ),

        verify_action=url_for(
            "email_verification.verify_registration"
        ),

        resend_action=url_for(
            "email_verification.resend_registration"
        ),

        back_url=url_for(
            "auth.register"
        ),

        back_text="Kembali ke halaman registrasi"
    )


# ==========================================
# HELPER: HALAMAN VERIFIKASI EMAIL BARU
# ==========================================

def render_change_email_verification(verification):

    return render_template(
        "auth/verify_email.html",

        email=verification.email,

        title="Verifikasi Email Baru",

        description=(
            "Masukkan kode enam digit yang telah kami kirim "
            "ke alamat email baru kamu untuk menyelesaikan "
            "perubahan email akun."
        ),

        verify_action=url_for(
            "email_verification.verify_change_email"
        ),

        resend_action=url_for(
            "email_verification.resend_change_email"
        ),

        back_url=url_for(
            "profile.index"
        ),

        back_text="Kembali ke halaman profil"
    )


# ==========================================
# VERIFIKASI REGISTRASI
# ==========================================

@email_verification_bp.route(
    "/registrasi",
    methods=["GET", "POST"]
)
def verify_registration():

    # Pengguna yang sudah login tidak perlu
    # melanjutkan verifikasi pendaftaran.

    if current_user.is_authenticated:

        return redirect(
            url_for("dashboard.index")
        )

    pending = get_pending_registration()

    if not pending:

        session.pop(
            "pending_registration_id",
            None
        )

        flash(
            "Sesi pendaftaran tidak ditemukan. Silakan daftar kembali.",
            "warning"
        )

        return redirect(
            url_for("auth.register")
        )

    now = datetime.utcnow()

    # ======================================
    # CEK MASA BERLAKU PENDAFTARAN
    # ======================================

    if pending.expires_at <= now:

        EmailVerification.query.filter_by(
            pending_registration_id=pending.id
        ).delete(
            synchronize_session=False
        )

        db.session.delete(pending)

        db.session.commit()

        session.pop(
            "pending_registration_id",
            None
        )

        flash(
            "Waktu pendaftaran telah berakhir. Silakan daftar kembali.",
            "warning"
        )

        return redirect(
            url_for("auth.register")
        )

    verification = get_latest_registration_otp(
        pending.id
    )

    if request.method == "POST":

        if not verification:

            flash(
                "Kode verifikasi belum tersedia. Silakan kirim ulang kode.",
                "warning"
            )

            return render_registration_verification(
                pending
            )

        # ==================================
        # CEK OTP SUDAH DIGUNAKAN
        # ==================================

        if verification.consumed_at is not None:

            flash(
                "Kode verifikasi sudah tidak aktif. Silakan minta kode baru.",
                "warning"
            )

            return render_registration_verification(
                pending
            )

        # ==================================
        # CEK MASA BERLAKU OTP
        # ==================================

        if verification.expires_at <= now:

            verification.consumed_at = now

            db.session.commit()

            flash(
                "Kode verifikasi sudah kedaluwarsa. Silakan kirim ulang kode.",
                "warning"
            )

            return render_registration_verification(
                pending
            )

        # ==================================
        # CEK JUMLAH PERCOBAAN
        # ==================================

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

            return render_registration_verification(
                pending
            )

        # ==================================
        # AMBIL KODE DARI FORM
        # ==================================

        code = request.form.get(
            "code",
            ""
        ).strip()

        verification.attempts += 1

        # ==================================
        # PERIKSA KODE OTP
        # ==================================

        valid = verify_otp(
            code,
            verification.otp_hash,
            "register",
            pending.email
        )

        if not valid:

            if verification.attempts >= max_attempts:

                verification.consumed_at = now

                flash(
                    "Kode salah dan batas percobaan sudah habis. Silakan kirim ulang kode.",
                    "danger"
                )

            else:

                sisa = (
                    max_attempts - verification.attempts
                )

                flash(
                    f"Kode verifikasi salah. Sisa percobaan: {sisa} kali.",
                    "danger"
                )

            db.session.commit()

            return render_registration_verification(
                pending
            )

        # ==================================
        # CEK ULANG USERNAME DAN EMAIL
        # ==================================

        duplicate_user = User.query.filter(
            or_(
                func.lower(User.username) == pending.username.lower(),
                func.lower(User.email) == pending.email.lower()
            )
        ).first()

        if duplicate_user:

            EmailVerification.query.filter_by(
                pending_registration_id=pending.id
            ).delete(
                synchronize_session=False
            )

            db.session.delete(pending)

            db.session.commit()

            session.pop(
                "pending_registration_id",
                None
            )

            flash(
                "Username atau email sudah digunakan oleh akun lain. Silakan lakukan pendaftaran kembali.",
                "warning"
            )

            return redirect(
                url_for("auth.register")
            )

        # ==================================
        # BUAT USER BARU
        # ==================================

        user = User(

            nama_lengkap=pending.nama_lengkap,

            nama_usaha=pending.nama_usaha,

            username=pending.username,

            email=pending.email,

            password_hash=pending.password_hash,

            email_verified=True,

            role="pemilik",

            is_active=True

        )

        try:

            db.session.add(user)

            db.session.flush()

            verification.consumed_at = now

            # Lepaskan relasi pending sebelum
            # menghapus pendaftaran sementara.

            verification.pending_registration_id = None

            db.session.delete(pending)

            db.session.commit()

        except IntegrityError:

            db.session.rollback()

            current_app.logger.exception(
                "Gagal membuat akun setelah verifikasi email."
            )

            flash(
                "Akun gagal dibuat karena username atau email sudah digunakan. Silakan coba kembali.",
                "danger"
            )

            return redirect(
                url_for("auth.register")
            )

        # ==================================
        # LOGIN OTOMATIS
        # ==================================

        session.pop(
            "pending_registration_id",
            None
        )

        login_user(user)

        flash(
            f"Email berhasil diverifikasi. Selamat datang, {user.nama_lengkap}!",
            "success"
        )

        return redirect(
            url_for("dashboard.index")
        )

    return render_registration_verification(
        pending
    )


# ==========================================
# KIRIM ULANG OTP REGISTRASI
# ==========================================

@email_verification_bp.route(
    "/registrasi/kirim-ulang",
    methods=["POST"]
)
def resend_registration():

    if current_user.is_authenticated:

        return redirect(
            url_for("dashboard.index")
        )

    pending = get_pending_registration()

    if not pending:

        session.pop(
            "pending_registration_id",
            None
        )

        flash(
            "Sesi pendaftaran tidak ditemukan. Silakan daftar kembali.",
            "warning"
        )

        return redirect(
            url_for("auth.register")
        )

    now = datetime.utcnow()

    # ======================================
    # CEK MASA BERLAKU PENDAFTARAN
    # ======================================

    if pending.expires_at <= now:

        EmailVerification.query.filter_by(
            pending_registration_id=pending.id
        ).delete(
            synchronize_session=False
        )

        db.session.delete(pending)

        db.session.commit()

        session.pop(
            "pending_registration_id",
            None
        )

        flash(
            "Waktu pendaftaran telah berakhir. Silakan daftar kembali.",
            "warning"
        )

        return redirect(
            url_for("auth.register")
        )

    latest = get_latest_registration_otp(
        pending.id
    )

    # ======================================
    # CEK JEDA PENGIRIMAN ULANG
    # ======================================

    if latest and now < latest.resend_available_at:

        remaining = math.ceil(
            (
                latest.resend_available_at - now
            ).total_seconds()
        )

        flash(
            f"Silakan tunggu {remaining} detik sebelum meminta kode baru.",
            "warning"
        )

        return redirect(
            url_for(
                "email_verification.verify_registration"
            )
        )

    # ======================================
    # NONAKTIFKAN OTP SEBELUMNYA
    # ======================================

    EmailVerification.query.filter(
        EmailVerification.pending_registration_id == pending.id,
        EmailVerification.purpose == "register",
        EmailVerification.consumed_at.is_(None)
    ).update(
        {
            "consumed_at": now
        },
        synchronize_session=False
    )

    # ======================================
    # BUAT OTP BARU
    # ======================================

    code = generate_otp()

    new_verification = EmailVerification(

        pending_registration_id=pending.id,

        purpose="register",

        email=pending.email,

        otp_hash=hash_otp(
            code,
            "register",
            pending.email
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

    # ======================================
    # KIRIM KODE KE EMAIL
    # ======================================

    try:

        send_otp_email(
            pending.email,
            code,
            "register"
        )

    except Exception:

        current_app.logger.exception(
            "Gagal mengirim ulang OTP registrasi."
        )

        new_verification.consumed_at = datetime.utcnow()

        db.session.commit()

        flash(
            "Email gagal dikirim. Periksa konfigurasi SMTP dan coba kembali setelah masa tunggu.",
            "danger"
        )

        return redirect(
            url_for(
                "email_verification.verify_registration"
            )
        )

    flash(
        "Kode verifikasi baru berhasil dikirim.",
        "success"
    )

    return redirect(
        url_for(
            "email_verification.verify_registration"
        )
    )


# ==========================================
# VERIFIKASI PERUBAHAN EMAIL
# ==========================================

@email_verification_bp.route(
    "/email-baru",
    methods=["GET", "POST"]
)
@login_required
def verify_change_email():

    verification = get_latest_change_email_otp(
        current_user.id
    )

    if not verification:

        flash(
            "Tidak ada permintaan perubahan email yang perlu diverifikasi.",
            "info"
        )

        return redirect(
            url_for("profile.index")
        )

    now = datetime.utcnow()

    email_akun = (
        current_user.email or ""
    ).strip().lower()

    email_tujuan = verification.email.lower()

    # ======================================
    # CEK EMAIL SUDAH BERHASIL DIGANTI
    # ======================================

    if (
        verification.consumed_at is not None
        and email_akun == email_tujuan
    ):

        flash(
            "Email tersebut sudah berhasil diverifikasi.",
            "success"
        )

        return redirect(
            url_for("profile.index")
        )

    # ======================================
    # CEK KEDALUWARSA
    # ======================================

    if (
        request.method == "GET"
        and verification.consumed_at is None
        and verification.expires_at <= now
    ):

        verification.consumed_at = now

        db.session.commit()

        flash(
            "Kode verifikasi telah kedaluwarsa. Silakan kirim ulang kode.",
            "warning"
        )

    # ======================================
    # PROSES VERIFIKASI OTP
    # ======================================

    if request.method == "POST":

        # ==================================
        # CEK OTP TIDAK AKTIF
        # ==================================

        if verification.consumed_at is not None:

            flash(
                "Kode verifikasi sudah tidak aktif. Silakan kirim ulang kode.",
                "warning"
            )

            return render_change_email_verification(
                verification
            )

        # ==================================
        # CEK KEDALUWARSA
        # ==================================

        if verification.expires_at <= now:

            verification.consumed_at = now

            db.session.commit()

            flash(
                "Kode verifikasi telah kedaluwarsa. Silakan kirim ulang kode.",
                "warning"
            )

            return render_change_email_verification(
                verification
            )

        # ==================================
        # CEK MAKSIMAL PERCOBAAN
        # ==================================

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

            return render_change_email_verification(
                verification
            )

        # ==================================
        # AMBIL KODE DARI FORM
        # ==================================

        code = request.form.get(
            "code",
            ""
        ).strip()

        verification.attempts += 1

        # ==================================
        # PERIKSA KODE OTP
        # ==================================

        valid = verify_otp(
            code,
            verification.otp_hash,
            "change_email",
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

                sisa = (
                    max_attempts - verification.attempts
                )

                flash(
                    f"Kode verifikasi salah. Sisa percobaan: {sisa} kali.",
                    "danger"
                )

            db.session.commit()

            return render_change_email_verification(
                verification
            )

        # ==================================
        # CEK EMAIL MASIH TERSEDIA
        # ==================================

        email_duplikat = (
            User.query
            .filter(
                func.lower(User.email) == email_tujuan,
                User.id != current_user.id
            )
            .first()
        )

        if email_duplikat:

            verification.consumed_at = now

            db.session.commit()

            flash(
                "Email baru sudah digunakan oleh akun lain. Silakan gunakan alamat email berbeda.",
                "danger"
            )

            return redirect(
                url_for("profile.index")
            )

        # ==================================
        # SIMPAN EMAIL BARU
        # ==================================

        try:

            current_user.email = verification.email

            current_user.email_verified = True

            verification.consumed_at = now

            # Nonaktifkan permintaan perubahan email
            # lain yang mungkin masih aktif.

            EmailVerification.query.filter(
                EmailVerification.user_id == current_user.id,
                EmailVerification.purpose == "change_email",
                EmailVerification.id != verification.id,
                EmailVerification.consumed_at.is_(None)
            ).update(
                {
                    "consumed_at": now
                },
                synchronize_session=False
            )

            db.session.commit()

        except IntegrityError:

            db.session.rollback()

            current_app.logger.exception(
                "Gagal menyimpan email baru setelah verifikasi."
            )

            flash(
                "Email gagal diperbarui karena alamat tersebut sudah digunakan atau terjadi konflik database.",
                "danger"
            )

            return redirect(
                url_for("profile.index")
            )

        # ==================================
        # VERIFIKASI BERHASIL
        # ==================================

        flash(
            "Selamat! Alamat email akun berhasil diperbarui dan diverifikasi.",
            "success"
        )

        return redirect(
            url_for("profile.index")
        )

    return render_change_email_verification(
        verification
    )


# ==========================================
# KIRIM ULANG OTP PERUBAHAN EMAIL
# ==========================================

@email_verification_bp.route(
    "/email-baru/kirim-ulang",
    methods=["POST"]
)
@login_required
def resend_change_email():

    latest = get_latest_change_email_otp(
        current_user.id
    )

    if not latest:

        flash(
            "Tidak ditemukan permintaan perubahan email.",
            "warning"
        )

        return redirect(
            url_for("profile.index")
        )

    now = datetime.utcnow()

    # ======================================
    # CEK EMAIL SUDAH BERHASIL DIGANTI
    # ======================================

    if (
        current_user.email
        and current_user.email.lower() == latest.email.lower()
    ):

        flash(
            "Email sudah berhasil diverifikasi.",
            "success"
        )

        return redirect(
            url_for("profile.index")
        )

    # ======================================
    # CEK EMAIL SUDAH DIGUNAKAN AKUN LAIN
    # ======================================

    email_duplikat = (
        User.query
        .filter(
            func.lower(User.email) == latest.email.lower(),
            User.id != current_user.id
        )
        .first()
    )

    if email_duplikat:

        latest.consumed_at = now

        db.session.commit()

        flash(
            "Email tersebut sudah digunakan oleh akun lain. Silakan gunakan email berbeda.",
            "danger"
        )

        return redirect(
            url_for("profile.index")
        )

    # ======================================
    # CEK JEDA PENGIRIMAN ULANG
    # ======================================

    if now < latest.resend_available_at:

        remaining = math.ceil(
            (
                latest.resend_available_at - now
            ).total_seconds()
        )

        flash(
            f"Silakan tunggu {remaining} detik sebelum meminta kode baru.",
            "warning"
        )

        return redirect(
            url_for(
                "email_verification.verify_change_email"
            )
        )

    # ======================================
    # NONAKTIFKAN OTP SEBELUMNYA
    # ======================================

    EmailVerification.query.filter(
        EmailVerification.user_id == current_user.id,
        EmailVerification.purpose == "change_email",
        EmailVerification.consumed_at.is_(None)
    ).update(
        {
            "consumed_at": now
        },
        synchronize_session=False
    )

    # ======================================
    # BUAT OTP BARU
    # ======================================

    code = generate_otp()

    new_verification = EmailVerification(

        user_id=current_user.id,

        pending_registration_id=None,

        purpose="change_email",

        email=latest.email,

        otp_hash=hash_otp(
            code,
            "change_email",
            latest.email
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

    # ======================================
    # KIRIM OTP KE EMAIL BARU
    # ======================================

    try:

        send_otp_email(
            new_verification.email,
            code,
            "change_email"
        )

    except Exception:

        current_app.logger.exception(
            "Gagal mengirim ulang OTP perubahan email."
        )

        new_verification.consumed_at = datetime.utcnow()

        db.session.commit()

        flash(
            "Email gagal dikirim. Periksa konfigurasi SMTP dan coba kembali setelah masa tunggu.",
            "danger"
        )

        return redirect(
            url_for(
                "email_verification.verify_change_email"
            )
        )

    flash(
        "Kode verifikasi baru berhasil dikirim ke email kamu.",
        "success"
    )

    return redirect(
        url_for(
            "email_verification.verify_change_email"
        )
    )
