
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



password_reset_bp = Blueprint(
    "password_reset",
    __name__,
    url_prefix="/password"
)



SESSION_OTP_ID = "password_reset_otp_id"
SESSION_EMAIL = "password_reset_email"

SESSION_VERIFIED_ID = "password_reset_verified_id"
SESSION_VERIFIED_UNTIL = "password_reset_verified_until"

RESET_AUTHORIZATION_SECONDS = 600



def clear_password_reset_session():

    session.pop(SESSION_OTP_ID, None)
    session.pop(SESSION_EMAIL, None)
    session.pop(SESSION_VERIFIED_ID, None)
    session.pop(SESSION_VERIFIED_UNTIL, None)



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


        clear_password_reset_session()

        session[SESSION_EMAIL] = email


        user = (
            User.query
            .filter(
                func.lower(User.email) == email,
                User.is_active.is_(True),
                User.email_verified.is_(True)
            )
            .first()
        )


        if user:

            latest = get_latest_reset_verification(
                user.id
            )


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


    if request.method == "POST":

        if not verification:

            flash(
                "Kode tidak dapat diverifikasi. Silakan mulai kembali proses reset password.",
                "warning"
            )

            return render_reset_verification(email)

        now = datetime.utcnow()


        if verification.consumed_at is not None:

            flash(
                "Kode verifikasi sudah tidak aktif. Silakan minta kode baru.",
                "warning"
            )

            return render_reset_verification(email)


        if verification.expires_at <= now:

            verification.consumed_at = now

            db.session.commit()

            flash(
                "Kode verifikasi sudah kedaluwarsa. Silakan kirim ulang kode.",
                "warning"
            )

            return render_reset_verification(email)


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


        code = request.form.get(
            "code",
            ""
        ).strip()

        verification.attempts += 1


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


        verification.consumed_at = now

        db.session.commit()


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
