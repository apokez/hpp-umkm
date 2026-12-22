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

from sqlalchemy import or_

from app.extensions import db
from app.models import PengeluaranOperasional


pengeluaran_bp = Blueprint(
    "pengeluaran",
    __name__,
    url_prefix="/pengeluaran"
)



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



class FieldValidationError(ValueError):

    def __init__(self, field, message):
        self.field = field
        super().__init__(message)



def render_form(
    pengeluaran=None,
    form_data=None,
    errors=None
):

    return render_template(
        "pengeluaran/form.html",

        pengeluaran=pengeluaran,

        kategori_list=KATEGORI,

        metode_list=METODE_PEMBAYARAN,

        today=date.today().isoformat(),

        form_data=(
            form_data
            if form_data is not None
            else request.form
        ),

        errors=errors or {}
    )



def parse_nominal(value):

    try:

        nominal = Decimal(
            str(value).strip()
        )

    except (
        InvalidOperation,
        ValueError,
        AttributeError,
        TypeError
    ):

        raise FieldValidationError(
            "nominal",
            "Nominal pengeluaran harus berupa angka yang valid."
        )

    if not nominal.is_finite() or nominal <= 0:

        raise FieldValidationError(
            "nominal",
            "Nominal pengeluaran harus lebih dari nol."
        )

    try:

        return nominal.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    except InvalidOperation:

        raise FieldValidationError(
            "nominal",
            "Nominal pengeluaran tidak valid."
        )



def parse_tanggal(value):

    try:

        return date.fromisoformat(
            str(value).strip()
        )

    except (ValueError, TypeError):

        raise FieldValidationError(
            "tanggal",
            "Tanggal pengeluaran tidak valid."
        )



def ambil_form():


    tanggal_input = request.form.get(
        "tanggal",
        ""
    ).strip()

    tanggal = parse_tanggal(
        tanggal_input
    )



    kategori = request.form.get(
        "kategori",
        ""
    ).strip()

    if kategori not in KATEGORI:

        raise FieldValidationError(
            "kategori",
            "Kategori pengeluaran tidak valid."
        )



    keterangan = request.form.get(
        "keterangan",
        ""
    ).strip()

    if not keterangan:

        raise FieldValidationError(
            "keterangan",
            "Keterangan pengeluaran wajib diisi."
        )

    if len(keterangan) > 150:

        raise FieldValidationError(
            "keterangan",
            "Keterangan maksimal 150 karakter."
        )



    nominal = parse_nominal(
        request.form.get(
            "nominal",
            ""
        )
    )



    metode = request.form.get(
        "metode_pembayaran",
        "tunai"
    ).strip()

    if metode not in METODE_PEMBAYARAN:

        raise FieldValidationError(
            "metode_pembayaran",
            "Metode pembayaran tidak valid."
        )



    catatan = request.form.get(
        "catatan",
        ""
    ).strip() or None

    if catatan and len(catatan) > 500:

        raise FieldValidationError(
            "catatan",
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



def get_pengeluaran_milik_user(id):

    return (
        PengeluaranOperasional.query
        .filter(
            PengeluaranOperasional.id == id,
            PengeluaranOperasional.user_id == current_user.id
        )
        .first_or_404()
    )



@pengeluaran_bp.route("/")
@login_required
def index():

    keyword = request.args.get(
        "q",
        ""
    ).strip()


    base_query = PengeluaranOperasional.query.filter(
        PengeluaranOperasional.user_id == current_user.id
    )

    query = base_query


    if keyword:

        query = query.filter(
            or_(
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


    jumlah_transaksi = base_query.count()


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



@pengeluaran_bp.route(
    "/tambah",
    methods=["GET", "POST"]
)
@login_required
def tambah():

    if request.method == "POST":

        try:


            data = ambil_form()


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



        except FieldValidationError as e:

            db.session.rollback()

            return render_form(
                pengeluaran=None,

                form_data=request.form,

                errors={
                    e.field: str(e)
                }
            )



        except ValueError as e:

            db.session.rollback()

            return render_form(
                pengeluaran=None,

                form_data=request.form,

                errors={
                    "_form": str(e)
                }
            )


        except (
            TypeError,
            InvalidOperation
        ):

            db.session.rollback()

            return render_form(
                pengeluaran=None,

                form_data=request.form,

                errors={
                    "_form": "Data pengeluaran tidak valid. Periksa kembali data yang dimasukkan."
                }
            )


        except Exception:

            db.session.rollback()

            raise



    return render_form(
        pengeluaran=None
    )



@pengeluaran_bp.route(
    "/edit/<int:id>",
    methods=["GET", "POST"]
)
@login_required
def edit(id):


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



        except FieldValidationError as e:

            db.session.rollback()

            return render_form(
                pengeluaran=pengeluaran,

                form_data=request.form,

                errors={
                    e.field: str(e)
                }
            )



        except ValueError as e:

            db.session.rollback()

            return render_form(
                pengeluaran=pengeluaran,

                form_data=request.form,

                errors={
                    "_form": str(e)
                }
            )


        except (
            TypeError,
            InvalidOperation
        ):

            db.session.rollback()

            return render_form(
                pengeluaran=pengeluaran,

                form_data=request.form,

                errors={
                    "_form": "Data pengeluaran tidak valid. Periksa kembali data yang dimasukkan."
                }
            )


        except Exception:

            db.session.rollback()

            raise



    return render_form(
        pengeluaran=pengeluaran
    )



@pengeluaran_bp.route(
    "/hapus/<int:id>",
    methods=["POST"]
)
@login_required
def hapus(id):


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