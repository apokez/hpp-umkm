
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


# HELPER VALIDASI

def parse_decimal(value, field_name):

    try:

        number = Decimal(str(value).strip())

        if not number.is_finite():
            raise ValueError

        return number

    except (
        InvalidOperation,
        ValueError,
        AttributeError
    ):

        raise ValueError(
            f"{field_name} harus berupa angka yang valid."
        )


def round_money(value):

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


# HELPER: MENGAMBIL PRODUK MILIK USER

def get_produk_milik_user(produk_id):

    return (
        Produk.query
        .filter(
            Produk.id == produk_id,
            Produk.user_id == current_user.id
        )
        .first_or_404()
    )


# HELPER: MENGAMBIL PENJUALAN MILIK USER

def get_penjualan_milik_user(penjualan_id):

    return (
        Penjualan.query
        .filter(
            Penjualan.id == penjualan_id,
            Penjualan.user_id == current_user.id
        )
        .first_or_404()
    )


# RIWAYAT PENJUALAN

@penjualan_bp.route("/")
@login_required
def index():

    keyword = request.args.get(
        "q", ""
    ).strip()

    # Hanya mengambil transaksi akun login
    base_query = Penjualan.query.filter(
        Penjualan.user_id == current_user.id
    )

    query = base_query.join(
        Penjualan.details
    )

    # PENCARIAN TRANSAKSI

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

    # JUMLAH TRANSAKSI MILIK USER

    jumlah_transaksi = base_query.count()

    # TOTAL PENJUALAN MILIK USER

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

    # TOTAL LABA KOTOR MILIK USER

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


# TAMBAH PENJUALAN

@penjualan_bp.route("/tambah", methods=["GET", "POST"])
@login_required
def tambah():

    # Hanya menampilkan produk milik akun login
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

            # DATA PRODUK

            produk_id_input = request.form.get(
                "produk_id", ""
            ).strip()

            if not produk_id_input:

                raise ValueError(
                    "Silakan pilih produk yang dijual."
                )

            try:

                produk_id = int(produk_id_input)

            except (ValueError, TypeError):

                raise ValueError(
                    "ID produk tidak valid."
                )

            if produk_id <= 0:

                raise ValueError(
                    "Produk tidak valid."
                )

            # VALIDASI KEPEMILIKAN PRODUK

            # Produk harus dimiliki akun login.
            # Penguncian membantu mencegah dua transaksi
            # bersamaan mengurangi stok yang sama.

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

                raise ValueError(
                    "Produk tidak ditemukan pada akun kamu."
                )

            if not produk.is_active:

                raise ValueError(
                    "Produk sudah tidak aktif."
                )

            # JUMLAH TERJUAL

            jumlah = parse_decimal(
                request.form.get("jumlah"),
                "Jumlah penjualan"
            )

            if jumlah <= 0:

                raise ValueError(
                    "Jumlah penjualan harus lebih dari 0."
                )

            if jumlah != jumlah.quantize(
                Decimal("0.001")
            ):

                raise ValueError(
                    "Jumlah maksimal menggunakan 3 angka desimal."
                )

            stok_sekarang = Decimal(
                str(produk.stok or 0)
            )

            if jumlah > stok_sekarang:

                raise ValueError(
                    f"Stok tidak mencukupi. "
                    f"Stok tersedia: {stok_sekarang} "
                    f"{produk.satuan_produk}."
                )

            # HARGA JUAL

            harga_jual = parse_decimal(
                request.form.get("harga_jual"),
                "Harga jual"
            )

            if harga_jual <= 0:

                raise ValueError(
                    "Harga jual harus lebih dari 0."
                )

            if harga_jual != round_money(harga_jual):

                raise ValueError(
                    "Harga jual maksimal dua angka desimal."
                )

            total_bruto = round_money(
                jumlah * harga_jual
            )

            # DISKON

            diskon = parse_decimal(
                request.form.get("diskon", "0"),
                "Diskon"
            )

            if diskon < 0:

                raise ValueError(
                    "Diskon tidak boleh negatif."
                )

            if diskon != round_money(diskon):

                raise ValueError(
                    "Diskon maksimal dua angka desimal."
                )

            if diskon > total_bruto:

                raise ValueError(
                    "Diskon tidak boleh melebihi total penjualan."
                )

            total_bersih = round_money(
                total_bruto - diskon
            )

            # HPP DAN KEUNTUNGAN

            hpp_per_unit = round_money(
                produk.hpp_rata_rata or 0
            )

            if hpp_per_unit <= 0:

                raise ValueError(
                    "HPP produk belum tersedia."
                )

            total_hpp = round_money(
                jumlah * hpp_per_unit
            )

            laba_kotor = round_money(
                total_bersih - total_hpp
            )

            # DATA PELANGGAN

            nama_pelanggan = request.form.get(
                "nama_pelanggan",
                ""
            ).strip() or None

            if (
                nama_pelanggan
                and len(nama_pelanggan) > 120
            ):

                raise ValueError(
                    "Nama pelanggan maksimal 120 karakter."
                )

            # METODE PEMBAYARAN

            metode = request.form.get(
                "metode_pembayaran",
                "tunai"
            )

            metode_valid = [
                "tunai",
                "transfer",
                "qris",
                "lainnya"
            ]

            if metode not in metode_valid:

                raise ValueError(
                    "Metode pembayaran tidak valid."
                )

            # CATATAN

            catatan = request.form.get(
                "catatan",
                ""
            ).strip() or None

            if catatan and len(catatan) > 500:

                raise ValueError(
                    "Catatan maksimal 500 karakter."
                )

            # NOMOR TRANSAKSI

            nomor_penjualan = (
                "PJ-"
                + date.today().strftime("%Y%m%d")
                + "-"
                + uuid4().hex[:6].upper()
            )

            # SIMPAN HEADER PENJUALAN

            penjualan = Penjualan(

                # Pemilik transaksi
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

            # SIMPAN DETAIL PENJUALAN

            detail = DetailPenjualan(

                penjualan_id=penjualan.id,

                produk_id=produk.id,

                nama_produk=produk.nama,

                jumlah=jumlah,

                harga_jual_satuan=harga_jual,

                diskon=diskon,

                subtotal=total_bersih,

                # Snapshot HPP saat penjualan
                hpp_per_unit=hpp_per_unit,

                total_hpp=total_hpp,

                laba_kotor=laba_kotor

            )

            db.session.add(detail)

            # KURANGI STOK PRODUK

            produk.stok = (
                stok_sekarang - jumlah
            )

            # Simpan harga jual terakhir
            produk.harga_jual = harga_jual

            # SIMPAN TRANSAKSI

            db.session.commit()

            flash(
                "Penjualan berhasil dicatat!",
                "success"
            )

            return redirect(
                url_for("penjualan.index")
            )

        except ValueError as e:

            db.session.rollback()

            flash(
                str(e),
                "danger"
            )

        except (
            TypeError,
            InvalidOperation
        ):

            db.session.rollback()

            flash(
                "Data penjualan tidak valid.",
                "danger"
            )

        except IntegrityError:

            db.session.rollback()

            flash(
                "Transaksi gagal disimpan. Silakan periksa data.",
                "danger"
            )

    return render_template(
        "penjualan/form.html",
        produk_list=produk_list
    )
