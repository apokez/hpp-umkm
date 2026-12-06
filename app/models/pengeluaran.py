
from app.extensions import db
from datetime import date


class PengeluaranOperasional(db.Model):

    __tablename__ = "pengeluaran_operasional"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Pemilik pengeluaran
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    tanggal = db.Column(
        db.Date,
        default=date.today,
        nullable=False
    )

    kategori = db.Column(
        db.String(50),
        nullable=False
    )

    keterangan = db.Column(
        db.String(150),
        nullable=False
    )

    nominal = db.Column(
        db.Numeric(15, 2),
        nullable=False
    )

    metode_pembayaran = db.Column(
        db.String(30),
        default="tunai",
        nullable=False
    )

    catatan = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    # Relasi pengguna
    user = db.relationship(
        "User",
        back_populates="pengeluaran"
    )

    def __repr__(self):
        return f"<PengeluaranOperasional {self.keterangan}>"
