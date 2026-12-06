
from app.extensions import db


class PendingRegistration(db.Model):

    __tablename__ = "pending_registrations"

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
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    expires_at = db.Column(
        db.DateTime,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    def __repr__(self):

        return f"<PendingRegistration {self.username}>"
