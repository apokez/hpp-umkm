
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import login_required, current_user

from datetime import date

from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP
)

from app.extensions import db
from app.models import PengeluaranOperasional


pengeluaran_bp = Blueprint(
    "pengeluaran",
    __name__,
    url_prefix="/pengeluaran"
)


# KONFIGURASI KATEGORI

KATEGORI = [
    "Transportasi",
    "Sewa Tempat",
    "Pemasaran",
    "Administrasi",
    "Perawatan",
    "Listrik dan Air",
    "Internet",
    "Lainnya"
]


METODE_PEMBAYARAN = [
    "tunai",
    "transfer",
    "qris",
    "lainnya"
]


# VALIDASI NOMINAL

def parse_nominal(value):

    try:

        nominal = Decimal(
            str(value).strip()
        )

        if not nominal.is_finite() or nominal <= 0:

            raise ValueError

        return nominal.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    except (
        InvalidOperation,
        ValueError,
        AttributeError
    ):

        raise ValueError(
            "Nominal pengeluaran harus lebih dari nol."
        )


# VALIDASI TANGGAL

def parse_tanggal(value):

    try:

        return date.fromisoformat(value)

    except (ValueError, TypeError):

        raise ValueError(
            "Tanggal pengeluaran tidak valid."
        )


# MENGAMBIL DATA FORM

def ambil_form():

    tanggal_input = request.form.get(
        "tanggal",
        ""
    ).strip()

    kategori = request.form.get(
        "kategori",
        ""
    ).strip()

    keterangan = request.form.get(
        "keterangan",
        ""
    ).strip()

    nominal = parse_nominal(
        request.form.get("nominal", "")
    )

    metode = request.form.get(
        "metode_pembayaran",
        "tunai"
    )

    catatan = request.form.get(
        "catatan",
        ""
    ).strip() or None

    tanggal = parse_tanggal(
        tanggal_input
    )

    if kategori not in KATEGORI:

        raise ValueError(
            "Kategori pengeluaran tidak valid."
        )

    if not keterangan:

        raise ValueError(
            "Keterangan pengeluaran wajib diisi."
        )

    if len(keterangan) > 150:

        raise ValueError(
            "Keterangan maksimal 150 karakter."
        )

    if metode not in METODE_PEMBAYARAN:

        raise ValueError(
            "Metode pembayaran tidak valid."
        )

    if catatan and len(catatan) > 500:

        raise ValueError(
            "Catatan maksimal 500 karakter."
        )

    return {
        "tanggal": tanggal,
        "kategori": kategori,
        "keterangan": keterangan,
        "nominal": nominal,
        "metode_pembayaran": metode,
        "catatan": catatan
    }


# HELPER: DATA PENGELUARAN MILIK USER

def get_pengeluaran_milik_user(id):

    return (
        PengeluaranOperasional.query
        .filter(
            PengeluaranOperasional.id == id,
            PengeluaranOperasional.user_id == current_user.id
        )
        .first_or_404()
    )


# RIWAYAT PENGELUARAN

@pengeluaran_bp.route("/")
@login_required
def index():

    keyword = request.args.get(
        "q",
        ""
    ).strip()

    # Hanya mengambil pengeluaran milik akun login
    base_query = PengeluaranOperasional.query.filter(
        PengeluaranOperasional.user_id == current_user.id
    )

    query = base_query

    # PENCARIAN PENGELUARAN

    if keyword:

        query = query.filter(
            db.or_(
                PengeluaranOperasional.kategori.ilike(
                    f"%{keyword}%"
                ),

                PengeluaranOperasional.keterangan.ilike(
                    f"%{keyword}%"
                )
            )
        )

    pengeluaran_list = (
        query
        .order_by(
            PengeluaranOperasional.tanggal.desc(),
            PengeluaranOperasional.id.desc()
        )
        .all()
    )

    # JUMLAH TRANSAKSI MILIK USER

    jumlah_transaksi = base_query.count()

    # TOTAL PENGELUARAN MILIK USER

    total_pengeluaran = sum(
        (
            Decimal(str(item.nominal or 0))
            for item in pengeluaran_list
        ),
        Decimal("0")
    )

    return render_template(
        "pengeluaran/index.html",

        pengeluaran_list=pengeluaran_list,

        jumlah_transaksi=jumlah_transaksi,

        total_pengeluaran=total_pengeluaran,

        keyword=keyword
    )


# TAMBAH PENGELUARAN

@pengeluaran_bp.route("/tambah", methods=["GET", "POST"])
@login_required
def tambah():

    if request.method == "POST":

        try:

            data = ambil_form()

            # Pengeluaran otomatis dimiliki akun login
            pengeluaran = PengeluaranOperasional(
                user_id=current_user.id,
                **data
            )

            db.session.add(pengeluaran)

            db.session.commit()

            flash(
                "Pengeluaran berhasil dicatat.",
                "success"
            )

            return redirect(
                url_for("pengeluaran.index")
            )

        except ValueError as e:

            db.session.rollback()

            flash(
                str(e),
                "danger"
            )

        except Exception:

            db.session.rollback()

            raise

    return render_template(
        "pengeluaran/form.html",

        pengeluaran=None,

        kategori_list=KATEGORI,

        metode_list=METODE_PEMBAYARAN,

        today=date.today().isoformat()
    )


# EDIT PENGELUARAN

@pengeluaran_bp.route(
    "/edit/<int:id>",
    methods=["GET", "POST"]
)
@login_required
def edit(id):

    # Hanya pemilik data yang boleh mengedit
    pengeluaran = get_pengeluaran_milik_user(id)

    if request.method == "POST":

        try:

            data = ambil_form()

            pengeluaran.tanggal = data["tanggal"]

            pengeluaran.kategori = data["kategori"]

            pengeluaran.keterangan = data["keterangan"]

            pengeluaran.nominal = data["nominal"]

            pengeluaran.metode_pembayaran = (
                data["metode_pembayaran"]
            )

            pengeluaran.catatan = data["catatan"]

            db.session.commit()

            flash(
                "Pengeluaran berhasil diperbarui.",
                "success"
            )

            return redirect(
                url_for("pengeluaran.index")
            )

        except ValueError as e:

            db.session.rollback()

            flash(
                str(e),
                "danger"
            )

        except Exception:

            db.session.rollback()

            raise

    return render_template(
        "pengeluaran/form.html",

        pengeluaran=pengeluaran,

        kategori_list=KATEGORI,

        metode_list=METODE_PEMBAYARAN,

        today=date.today().isoformat()
    )


# HAPUS PENGELUARAN

@pengeluaran_bp.route(
    "/hapus/<int:id>",
    methods=["POST"]
)
@login_required
def hapus(id):

    # Tidak bisa menghapus data pengguna lain
    pengeluaran = get_pengeluaran_milik_user(id)

    db.session.delete(pengeluaran)

    db.session.commit()

    flash(
        "Data pengeluaran berhasil dihapus.",
        "success"
    )

    return redirect(
        url_for("pengeluaran.index")
    )
