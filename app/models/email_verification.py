
from app.extensions import db


class EmailVerification(db.Model):

    __tablename__ = "email_verifications"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Akun yang sedang mengganti email.
    # Kosong untuk registrasi baru.

    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=True
    )

    # Pendaftaran sementara.
    # Kosong untuk perubahan email.

    pending_registration_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "pending_registrations.id",
            ondelete="CASCADE"
        ),
        nullable=True
    )

    # register atau change_email

    purpose = db.Column(
        db.String(30),
        nullable=False
    )

    # Email tujuan kode OTP

    email = db.Column(
        db.String(120),
        nullable=False
    )

    # OTP disimpan dalam bentuk hash

    otp_hash = db.Column(
        db.String(64),
        nullable=False
    )

    # Masa berlaku OTP

    expires_at = db.Column(
        db.DateTime,
        nullable=False
    )

    # Waktu pengguna boleh meminta OTP baru

    resend_available_at = db.Column(
        db.DateTime,
        nullable=False
    )

    # Maksimal percobaan diverifikasi melalui route

    attempts = db.Column(
        db.Integer,
        default=0,
        nullable=False
    )

    # Kode sudah digunakan atau belum

    consumed_at = db.Column(
        db.DateTime,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    __table_args__ = (
        db.Index(
            "ix_email_verification_lookup",
            "purpose",
            "email",
            "created_at"
        ),
    )

    def __repr__(self):

        return f"<EmailVerification {self.email}>"
