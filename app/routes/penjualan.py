from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import login_required, current_user

from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP
)

from datetime import date
from uuid import uuid4

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db

from app.models import (
    Produk,
    Penjualan,
    DetailPenjualan
)


penjualan_bp = Blueprint(
    "penjualan",
    __name__,
    url_prefix="/penjualan"
)



class FieldValidationError(ValueError):

    def __init__(self, field, message):
        self.field = field
        super().__init__(message)



def render_form(
    produk_list,
    form_data=None,
    errors=None
):

    return render_template(
        "penjualan/form.html",

        produk_list=produk_list,

        form_data=(
            form_data
            if form_data is not None
            else request.form
        ),

        errors=errors or {}
    )



def parse_decimal(value, field_name, input_name):

    try:

        number = Decimal(str(value).strip())

    except (
        InvalidOperation,
        ValueError,
        AttributeError,
        TypeError
    ):

        raise FieldValidationError(
            input_name,
            f"{field_name} harus berupa angka yang valid."
        )

    if not number.is_finite():

        raise FieldValidationError(
            input_name,
            f"{field_name} harus berupa angka yang valid."
        )

    return number



def round_money(value):

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )



def format_angka(value):

    return format(
        Decimal(str(value)).normalize(),
        "f"
    )



def get_produk_milik_user(produk_id):

    return (
        Produk.query
        .filter(
            Produk.id == produk_id,
            Produk.user_id == current_user.id
        )
        .first_or_404()
    )



def get_penjualan_milik_user(penjualan_id):

    return (
        Penjualan.query
        .filter(
            Penjualan.id == penjualan_id,
            Penjualan.user_id == current_user.id
        )
        .first_or_404()
    )



@penjualan_bp.route("/")
@login_required
def index():

    keyword = request.args.get(
        "q", ""
    ).strip()


    base_query = Penjualan.query.filter(
        Penjualan.user_id == current_user.id
    )

    query = base_query.join(
        Penjualan.details
    )


    if keyword:

        query = query.filter(
            or_(
                Penjualan.nomor_penjualan.ilike(
                    f"%{keyword}%"
                ),

                Penjualan.nama_pelanggan.ilike(
                    f"%{keyword}%"
                ),

                DetailPenjualan.nama_produk.ilike(
                    f"%{keyword}%"
                )
            )
        )

    penjualan_list = (
        query
        .distinct()
        .order_by(
            Penjualan.tanggal.desc(),
            Penjualan.id.desc()
        )
        .all()
    )


    jumlah_transaksi = base_query.count()


    total_penjualan = (
        db.session.query(
            func.coalesce(
                func.sum(Penjualan.total_bersih),
                0
            )
        )
        .filter(
            Penjualan.user_id == current_user.id
        )
        .scalar()
    )


    total_laba = (
        db.session.query(
            func.coalesce(
                func.sum(Penjualan.laba_kotor),
                0
            )
        )
        .filter(
            Penjualan.user_id == current_user.id
        )
        .scalar()
    )

    return render_template(
        "penjualan/index.html",

        penjualan_list=penjualan_list,

        jumlah_transaksi=jumlah_transaksi,

        total_penjualan=total_penjualan,

        total_laba=total_laba,

        keyword=keyword
    )



@penjualan_bp.route(
    "/tambah",
    methods=["GET", "POST"]
)
@login_required
def tambah():


    produk_list = (
        Produk.query
        .filter(
            Produk.user_id == current_user.id,
            Produk.is_active.is_(True),
            Produk.stok > 0,
            Produk.hpp_rata_rata > 0
        )
        .order_by(
            Produk.nama.asc()
        )
        .all()
    )

    if request.method == "POST":

        try:


            produk_id_input = request.form.get(
                "produk_id", ""
            ).strip()

            if not produk_id_input:

                raise FieldValidationError(
                    "produk_id",
                    "Silakan pilih produk yang dijual."
                )

            try:

                produk_id = int(produk_id_input)

            except (ValueError, TypeError):

                raise FieldValidationError(
                    "produk_id",
                    "ID produk tidak valid."
                )

            if produk_id <= 0:

                raise FieldValidationError(
                    "produk_id",
                    "Produk tidak valid."
                )




            produk = (
                Produk.query
                .filter(
                    Produk.id == produk_id,
                    Produk.user_id == current_user.id
                )
                .with_for_update()
                .first()
            )

            if not produk:

                raise FieldValidationError(
                    "produk_id",
                    "Produk tidak ditemukan pada akun kamu."
                )

            if not produk.is_active:

                raise FieldValidationError(
                    "produk_id",
                    "Produk sudah tidak aktif."
                )



            jumlah = parse_decimal(
                request.form.get("jumlah"),
                "Jumlah penjualan",
                "jumlah"
            )

            if jumlah <= 0:

                raise FieldValidationError(
                    "jumlah",
                    "Jumlah penjualan harus lebih dari 0."
                )

            if jumlah != jumlah.quantize(
                Decimal("0.001")
            ):

                raise FieldValidationError(
                    "jumlah",
                    "Jumlah maksimal menggunakan 3 angka desimal."
                )

            stok_sekarang = Decimal(
                str(produk.stok or 0)
            )

            if jumlah > stok_sekarang:

                stok_tampil = format_angka(
                    stok_sekarang
                )

                raise FieldValidationError(
                    "jumlah",
                    f"Stok tidak mencukupi. "
                    f"Stok tersedia: {stok_tampil} "
                    f"{produk.satuan_produk}."
                )



            harga_jual = parse_decimal(
                request.form.get("harga_jual"),
                "Harga jual",
                "harga_jual"
            )

            if harga_jual <= 0:

                raise FieldValidationError(
                    "harga_jual",
                    "Harga jual harus lebih dari 0."
                )

            if harga_jual != round_money(harga_jual):

                raise FieldValidationError(
                    "harga_jual",
                    "Harga jual maksimal dua angka desimal."
                )

            total_bruto = round_money(
                jumlah * harga_jual
            )



            diskon = parse_decimal(
                request.form.get("diskon", "0"),
                "Diskon",
                "diskon"
            )

            if diskon < 0:

                raise FieldValidationError(
                    "diskon",
                    "Diskon tidak boleh negatif."
                )

            if diskon != round_money(diskon):

                raise FieldValidationError(
                    "diskon",
                    "Diskon maksimal dua angka desimal."
                )

            if diskon > total_bruto:

                raise FieldValidationError(
                    "diskon",
                    "Diskon tidak boleh melebihi total penjualan."
                )

            total_bersih = round_money(
                total_bruto - diskon
            )



            hpp_per_unit = round_money(
                produk.hpp_rata_rata or 0
            )

            if hpp_per_unit <= 0:

                raise FieldValidationError(
                    "produk_id",
                    "HPP produk belum tersedia."
                )

            total_hpp = round_money(
                jumlah * hpp_per_unit
            )

            laba_kotor = round_money(
                total_bersih - total_hpp
            )



            nama_pelanggan = request.form.get(
                "nama_pelanggan",
                ""
            ).strip() or None

            if (
                nama_pelanggan
                and len(nama_pelanggan) > 120
            ):

                raise FieldValidationError(
                    "nama_pelanggan",
                    "Nama pelanggan maksimal 120 karakter."
                )



            metode = request.form.get(
                "metode_pembayaran",
                "tunai"
            ).strip()

            metode_valid = [
                "tunai",
                "transfer",
                "qris",
                "lainnya"
            ]

            if metode not in metode_valid:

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



            nomor_penjualan = (
                "PJ-"
                + date.today().strftime("%Y%m%d")
                + "-"
                + uuid4().hex[:6].upper()
            )



            penjualan = Penjualan(


                user_id=current_user.id,

                nomor_penjualan=nomor_penjualan,

                tanggal=date.today(),

                nama_pelanggan=nama_pelanggan,

                metode_pembayaran=metode,

                status_pembayaran="lunas",

                total_bruto=total_bruto,

                diskon_total=diskon,

                total_bersih=total_bersih,

                total_hpp=total_hpp,

                laba_kotor=laba_kotor,

                catatan=catatan

            )

            db.session.add(penjualan)

            db.session.flush()



            detail = DetailPenjualan(

                penjualan_id=penjualan.id,

                produk_id=produk.id,

                nama_produk=produk.nama,

                jumlah=jumlah,

                harga_jual_satuan=harga_jual,

                diskon=diskon,

                subtotal=total_bersih,


                hpp_per_unit=hpp_per_unit,

                total_hpp=total_hpp,

                laba_kotor=laba_kotor

            )

            db.session.add(detail)



            produk.stok = (
                stok_sekarang - jumlah
            )


            produk.harga_jual = harga_jual



            db.session.commit()

            flash(
                "Penjualan berhasil dicatat!",
                "success"
            )

            return redirect(
                url_for("penjualan.index")
            )



        except FieldValidationError as e:

            db.session.rollback()

            return render_form(
                produk_list,

                form_data=request.form,

                errors={
                    e.field: str(e)
                }
            )



        except ValueError as e:

            db.session.rollback()

            return render_form(
                produk_list,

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
                produk_list,

                form_data=request.form,

                errors={
                    "_form": "Data penjualan tidak valid."
                }
            )



        except IntegrityError:

            db.session.rollback()

            return render_form(
                produk_list,

                form_data=request.form,

                errors={
                    "_form": "Transaksi gagal disimpan. Silakan periksa data."
                }
            )


        except Exception:

            db.session.rollback()

            raise



    return render_form(produk_list)