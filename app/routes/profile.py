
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


# ==========================================
# PROFILE BLUEPRINT
# ==========================================

profile_bp = Blueprint(
    "profile",
    __name__,
    url_prefix="/profil"
)


# ==========================================
# HELPER: OTP PERUBAHAN EMAIL TERBARU
# ==========================================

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


# ==========================================
# HALAMAN PROFIL
# ==========================================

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

            # ==================================
            # 1. VALIDASI NAMA LENGKAP
            # ==================================

            if not nama_lengkap:

                raise ValueError(
                    "Nama lengkap wajib diisi."
                )

            if len(nama_lengkap) > 100:

                raise ValueError(
                    "Nama lengkap maksimal 100 karakter."
                )


            # ==================================
            # 2. VALIDASI NAMA USAHA
            # ==================================

            if len(nama_usaha) > 150:

                raise ValueError(
                    "Nama usaha maksimal 150 karakter."
                )


            # ==================================
            # 3. VALIDASI EMAIL
            # ==================================

            if not email:

                raise ValueError(
                    "Alamat email wajib diisi karena digunakan untuk login."
                )

            if (
                len(email) > 120
                or not re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    email
                )
            ):

                raise ValueError(
                    "Format email tidak valid."
                )


            # ==================================
            # 4. CEK APAKAH EMAIL BERUBAH
            # ==================================

            email_lama = (
                current_user.email or ""
            ).strip().lower()

            email_berubah = email != email_lama

            now = datetime.utcnow()


            # ==================================
            # 5. CEK EMAIL JIKA ADA PERUBAHAN
            # ==================================

            if email_berubah:

                # Periksa email yang sudah digunakan akun lain.

                email_duplikat = (
                    User.query
                    .filter(
                        func.lower(User.email) == email,
                        User.id != current_user.id
                    )
                    .first()
                )

                if email_duplikat:

                    raise ValueError(
                        "Email sudah digunakan oleh akun lain."
                    )


                # Periksa apakah email sedang menunggu
                # verifikasi oleh akun pengguna lain.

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

                    raise ValueError(
                        "Email tersebut sedang dalam proses verifikasi oleh akun lain."
                    )


            # ==================================
            # 6. PERBARUI NAMA DAN NAMA USAHA
            # ==================================

            current_user.nama_lengkap = nama_lengkap

            current_user.nama_usaha = (
                nama_usaha or None
            )


            # ==================================
            # 7. JIKA EMAIL TIDAK BERUBAH
            # ==================================

            if not email_berubah:

                db.session.commit()

                flash(
                    "Profil berhasil diperbarui!",
                    "success"
                )

                return redirect(
                    url_for("profile.index")
                )


            # ==================================
            # 8. CEK PERMINTAAN OTP SEBELUMNYA
            # ==================================

            latest = get_latest_change_email_verification(
                current_user.id
            )

            # Jika pengguna sedang memverifikasi
            # email yang sama, lanjutkan proses sebelumnya.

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


            # ==================================
            # 9. NONAKTIFKAN OTP SEBELUMNYA
            # ==================================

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


            # ==================================
            # 10. BUAT OTP BARU
            # ==================================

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

            # Simpan nama, nama usaha, serta permintaan OTP.
            # Email utama akun BELUM diubah.

            db.session.commit()


            # ==================================
            # 11. KIRIM OTP KE EMAIL BARU
            # ==================================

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


            # ==================================
            # 12. BERHASIL MEMINTA VERIFIKASI
            # ==================================

            flash(
                "Informasi profil berhasil diperbarui. Kode OTP telah dikirim ke email baru.",
                "success"
            )

            return redirect(
                url_for(
                    "email_verification.verify_change_email"
                )
            )


        except ValueError as e:

            db.session.rollback()

            flash(
                str(e),
                "danger"
            )


        except IntegrityError:

            db.session.rollback()

            flash(
                "Email sudah digunakan oleh akun lain atau terjadi konflik data.",
                "danger"
            )


        except Exception:

            db.session.rollback()

            current_app.logger.exception(
                "Terjadi kesalahan ketika memperbarui profil."
            )

            flash(
                "Terjadi kesalahan saat memperbarui profil. Silakan coba kembali.",
                "danger"
            )


    # ==========================================
    # AMBIL EMAIL YANG MENUNGGU VERIFIKASI
    # ==========================================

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
        pending_email=pending_email
    )
