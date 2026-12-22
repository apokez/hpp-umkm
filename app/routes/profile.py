from datetime import datetime, timedelta
import re

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    current_app
)

from flask_login import login_required, current_user

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User
from app.models.email_verification import EmailVerification

from app.services.otp_service import (
    generate_otp,
    hash_otp
)

from app.services.email_service import send_otp_email



profile_bp = Blueprint(
    "profile",
    __name__,
    url_prefix="/profil"
)



class FieldValidationError(ValueError):

    def __init__(self, field, message):
        self.field = field
        super().__init__(message)



def get_latest_change_email_verification(user_id):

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



def render_profile(form_data=None, errors=None):

    latest = get_latest_change_email_verification(
        current_user.id
    )

    pending_email = None

    if latest:

        email_lama = (
            current_user.email or ""
        ).strip().lower()

        if latest.email.lower() != email_lama:

            pending_email = latest.email

    return render_template(
        "profile/index.html",

        pending_email=pending_email,

        form_data=(
            form_data
            if form_data is not None
            else request.form
        ),

        errors=errors or {}
    )



@profile_bp.route("/", methods=["GET", "POST"])
@login_required
def index():

    if request.method == "POST":

        nama_lengkap = request.form.get(
            "nama_lengkap",
            ""
        ).strip()

        nama_usaha = request.form.get(
            "nama_usaha",
            ""
        ).strip()

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        try:


            if not nama_lengkap:

                raise FieldValidationError(
                    "nama_lengkap",
                    "Nama lengkap wajib diisi."
                )

            if len(nama_lengkap) > 100:

                raise FieldValidationError(
                    "nama_lengkap",
                    "Nama lengkap maksimal 100 karakter."
                )



            if len(nama_usaha) > 150:

                raise FieldValidationError(
                    "nama_usaha",
                    "Nama usaha maksimal 150 karakter."
                )



            if not email:

                raise FieldValidationError(
                    "email",
                    "Alamat email wajib diisi karena digunakan untuk login."
                )

            if (
                len(email) > 120
                or not re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    email
                )
            ):

                raise FieldValidationError(
                    "email",
                    "Format email tidak valid."
                )



            email_lama = (
                current_user.email or ""
            ).strip().lower()

            email_berubah = email != email_lama

            now = datetime.utcnow()



            if email_berubah:


                email_duplikat = (
                    User.query
                    .filter(
                        func.lower(User.email) == email,
                        User.id != current_user.id
                    )
                    .first()
                )

                if email_duplikat:

                    raise FieldValidationError(
                        "email",
                        "Email sudah digunakan oleh akun lain."
                    )



                email_sedang_diproses = (
                    EmailVerification.query
                    .filter(
                        EmailVerification.purpose == "change_email",
                        func.lower(EmailVerification.email) == email,
                        EmailVerification.user_id != current_user.id,
                        EmailVerification.consumed_at.is_(None),
                        EmailVerification.expires_at > now
                    )
                    .first()
                )

                if email_sedang_diproses:

                    raise FieldValidationError(
                        "email",
                        "Email tersebut sedang dalam proses verifikasi oleh akun lain."
                    )



            current_user.nama_lengkap = nama_lengkap

            current_user.nama_usaha = (
                nama_usaha or None
            )



            if not email_berubah:

                db.session.commit()

                flash(
                    "Profil berhasil diperbarui!",
                    "success"
                )

                return redirect(
                    url_for("profile.index")
                )



            latest = get_latest_change_email_verification(
                current_user.id
            )


            if (
                latest
                and latest.email.lower() == email
            ):

                db.session.commit()

                flash(
                    "Email baru masih menunggu verifikasi. Silakan masukkan kode OTP yang telah dikirim.",
                    "info"
                )

                return redirect(
                    url_for(
                        "email_verification.verify_change_email"
                    )
                )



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



            code = generate_otp()

            verification = EmailVerification(

                user_id=current_user.id,

                pending_registration_id=None,

                purpose="change_email",

                email=email,

                otp_hash=hash_otp(
                    code,
                    "change_email",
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



            try:

                send_otp_email(
                    email,
                    code,
                    "change_email"
                )

            except Exception:

                current_app.logger.exception(
                    "Gagal mengirim OTP perubahan email."
                )

                verification.consumed_at = datetime.utcnow()

                db.session.commit()

                flash(
                    "Email gagal dikirim. Periksa konfigurasi SMTP atau coba kirim ulang setelah masa tunggu.",
                    "danger"
                )

                return redirect(
                    url_for(
                        "email_verification.verify_change_email"
                    )
                )



            flash(
                "Informasi profil berhasil diperbarui. Kode OTP telah dikirim ke email baru.",
                "success"
            )

            return redirect(
                url_for(
                    "email_verification.verify_change_email"
                )
            )



        except FieldValidationError as e:

            db.session.rollback()

            return render_profile(
                form_data=request.form,

                errors={
                    e.field: str(e)
                }
            )



        except ValueError as e:

            db.session.rollback()

            return render_profile(
                form_data=request.form,

                errors={
                    "_form": str(e)
                }
            )



        except IntegrityError:

            db.session.rollback()

            return render_profile(
                form_data=request.form,

                errors={
                    "email": "Email sudah digunakan oleh akun lain atau terjadi konflik data."
                }
            )



        except Exception:

            db.session.rollback()

            current_app.logger.exception(
                "Terjadi kesalahan ketika memperbarui profil."
            )

            return render_profile(
                form_data=request.form,

                errors={
                    "_form": "Terjadi kesalahan saat memperbarui profil. Silakan coba kembali."
                }
            )



    return render_profile()