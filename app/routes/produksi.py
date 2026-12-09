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

from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db

from app.models import (
    BahanBaku,
    Produk,
    Produksi,
    DetailProduksi,
    BiayaProduksi
)


produksi_bp = Blueprint(
    "produksi",
    __name__,
    url_prefix="/produksi"
)


# KONFIGURASI SATUAN BAHAN BAKU

UNIT_CONFIG = {
    "g": {
        "label": "Gram",
        "base": "g",
        "factor": Decimal("1")
    },

    "kg": {
        "label": "Kilogram",
        "base": "g",
        "factor": Decimal("1000")
    },

    "ml": {
        "label": "Mililiter",
        "base": "ml",
        "factor": Decimal("1")
    },

    "liter": {
        "label": "Liter",
        "base": "ml",
        "factor": Decimal("1000")
    },

    "pcs": {
        "label": "Pcs",
        "base": "pcs",
        "factor": Decimal("1")
    }
}


# SATUAN PRODUK

SATUAN_PRODUK_VALID = {
    "pcs",
    "bungkus",
    "botol",
    "box",
    "pack"
}


# VALIDASI PER KOLOM

class FieldValidationError(ValueError):

    def __init__(self, field, message):
        self.field = field
        super().__init__(message)


# FUNGSI BANTU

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


def parse_decimal_collecting_error(value, field_name, input_name, errors):

    try:
        return parse_decimal(value, field_name, input_name)
    except FieldValidationError as error:
        errors.setdefault(error.field, str(error))
        return Decimal("0")


def parse_quantity_collecting_errors(value, field_name, input_name, errors):

    quantity = parse_decimal_collecting_error(
        value,
        field_name,
        input_name,
        errors
    )

    if quantity <= 0:
        errors.setdefault(input_name, f"{field_name} harus lebih dari nol.")
    elif quantity != quantity.quantize(Decimal("0.001")):
        errors.setdefault(
            input_name,
            f"{field_name} maksimal 3 angka desimal."
        )

    return quantity


def round_money(value):

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


# HELPER: RENDER FORM

def render_form(
    bahan_list,
    form_data=None,
    errors=None
):

    return render_template(
        "produksi/form.html",

        bahan_list=bahan_list,

        unit_config=UNIT_CONFIG,

        satuan_produk_valid=SATUAN_PRODUK_VALID,

        form_data=(
            form_data
            if form_data is not None
            else request.form
        ),

        errors=errors or {}
    )


# HELPER: BAHAN MILIK USER

def get_bahan_milik_user(bahan_id):

    return (
        BahanBaku.query
        .filter(
            BahanBaku.id == bahan_id,
            BahanBaku.user_id == current_user.id
        )
        .first_or_404()
    )


# HELPER: PRODUK MILIK USER

def get_produk_milik_user(produk_id):

    return (
        Produk.query
        .filter(
            Produk.id == produk_id,
            Produk.user_id == current_user.id
        )
        .first_or_404()
    )


# HELPER: PRODUKSI MILIK USER

def get_produksi_milik_user(produksi_id):

    return (
        Produksi.query
        .filter(
            Produksi.id == produksi_id,
            Produksi.user_id == current_user.id
        )
        .first_or_404()
    )


# RIWAYAT PRODUKSI / HPP

@produksi_bp.route("/")
@login_required
def index():

    # Hanya mengambil riwayat produksi milik akun login

    base_query = Produksi.query.filter(
        Produksi.user_id == current_user.id
    )

    produksi_list = (
        base_query
        .order_by(
            Produksi.tanggal.desc(),
            Produksi.id.desc()
        )
        .all()
    )

    jumlah_produksi = base_query.count()

    # Total biaya produksi milik user

    total_biaya = (
        db.session.query(
            func.coalesce(
                func.sum(Produksi.total_biaya_produksi),
                0
            )
        )
        .filter(
            Produksi.user_id == current_user.id
        )
        .scalar()
    )

    return render_template(
        "produksi/index.html",

        produksi_list=produksi_list,

        jumlah_produksi=jumlah_produksi,

        total_biaya=total_biaya
    )


# FORM PERHITUNGAN HPP

@produksi_bp.route(
    "/tambah",
    methods=["GET", "POST"]
)
@login_required
def tambah():

    # Hanya menampilkan bahan aktif milik user

    bahan_list = (
        BahanBaku.query
        .filter(
            BahanBaku.user_id == current_user.id,
            BahanBaku.is_active.is_(True),
            BahanBaku.stok > 0
        )
        .order_by(
            BahanBaku.nama.asc()
        )
        .all()
    )

    # TAMPILKAN FORM

    if request.method == "GET":

        return render_form(bahan_list)

    errors = {}

    try:

        # ==========================================
        # 1. DATA PRODUK
        # ==========================================

        nama_produk = request.form.get(
            "nama_produk",
            ""
        ).strip()

        satuan_produk = request.form.get(
            "satuan_produk",
            "pcs"
        ).strip().lower()

        if not nama_produk:
            errors["nama_produk"] = "Nama produk wajib diisi."
        elif len(nama_produk) > 120:
            errors["nama_produk"] = "Nama produk maksimal 120 karakter."

        if satuan_produk not in SATUAN_PRODUK_VALID:
            errors["satuan_produk"] = "Satuan produk tidak valid."


        # ==========================================
        # 2. JUMLAH HASIL PRODUKSI
        # ==========================================

        jumlah_hasil = parse_decimal_collecting_error(
            request.form.get("jumlah_hasil"),
            "Jumlah produk",
            "jumlah_hasil",
            errors
        )

        if jumlah_hasil <= 0:
            errors.setdefault(
                "jumlah_hasil",
                "Jumlah produk harus lebih dari nol."
            )

        # Jumlah hasil harus bilangan bulat

        if (
            jumlah_hasil > 0
            and jumlah_hasil != jumlah_hasil.to_integral_value()
        ):
            errors.setdefault(
                "jumlah_hasil",
                "Jumlah hasil produk harus berupa bilangan bulat. "
                "Contoh: 30 pcs, bukan 30,5 pcs."
            )

        if jumlah_hasil > 0:
            jumlah_hasil = jumlah_hasil.to_integral_value()


        # ==========================================
        # 3. BIAYA TENAGA KERJA DAN OVERHEAD
        # ==========================================

        biaya_tenaga = parse_decimal_collecting_error(
            request.form.get("biaya_tenaga", "0"),
            "Biaya tenaga kerja",
            "biaya_tenaga",
            errors
        )

        biaya_overhead = parse_decimal_collecting_error(
            request.form.get("biaya_overhead", "0"),
            "Biaya overhead",
            "biaya_overhead",
            errors
        )

        if biaya_tenaga < 0:
            errors.setdefault(
                "biaya_tenaga",
                "Biaya tenaga kerja tidak boleh negatif."
            )

        if biaya_overhead < 0:
            errors.setdefault(
                "biaya_overhead",
                "Biaya overhead tidak boleh negatif."
            )

        if (
            biaya_tenaga >= 0
            and biaya_tenaga != round_money(biaya_tenaga)
        ):
            errors.setdefault(
                "biaya_tenaga",
                "Biaya tenaga kerja maksimal menggunakan dua angka desimal."
            )

        if (
            biaya_overhead >= 0
            and biaya_overhead != round_money(biaya_overhead)
        ):
            errors.setdefault(
                "biaya_overhead",
                "Biaya overhead maksimal menggunakan dua angka desimal."
            )


        # ==========================================
        # 4. DATA BAHAN YANG DIGUNAKAN
        # ==========================================

        bahan_ids = request.form.getlist("bahan_id[]")

        jumlah_inputs = request.form.getlist("jumlah[]")

        satuan_inputs = request.form.getlist("satuan[]")

        if not bahan_ids:
            errors["_form"] = "Tambahkan minimal satu bahan baku."

        if not (
            len(bahan_ids)
            == len(jumlah_inputs)
            == len(satuan_inputs)
        ):
            errors.setdefault(
                "_form",
                "Data bahan baku tidak lengkap. Periksa kembali setiap baris bahan."
            )

        bahan_terpakai = []

        bahan_dipilih = set()

        total_biaya_bahan = Decimal("0")


        # ==========================================
        # 5. VALIDASI DAN KALKULASI BAHAN
        # ==========================================

        for index, (
            bahan_id,
            jumlah_input,
            satuan_input
        ) in enumerate(
            zip(
                bahan_ids,
                jumlah_inputs,
                satuan_inputs
            )
        ):

            # Kunci error berdasarkan nomor baris.
            # Contoh: jumlah_0, jumlah_1, dan seterusnya.

            field_bahan = f"bahan_id_{index}"

            field_jumlah = f"jumlah_{index}"

            field_satuan = f"satuan_{index}"


            # VALIDASI ID BAHAN

            row_error_count = len(errors)

            if not bahan_id:
                errors.setdefault(
                    field_bahan,
                    "Pilih bahan baku pada baris ini."
                )
                bahan = None
            else:
                try:
                    bahan_id = int(bahan_id)
                except (ValueError, TypeError):
                    errors.setdefault(
                        field_bahan,
                        "ID bahan baku tidak valid."
                    )
                    bahan = None
                else:
                    bahan = None

            if bahan is None and isinstance(bahan_id, int) and bahan_id <= 0:
                errors.setdefault(field_bahan, "Bahan baku tidak valid.")

            if bahan is None and field_bahan in errors:
                jumlah_input = parse_quantity_collecting_errors(
                    jumlah_input,
                    "Jumlah bahan",
                    field_jumlah,
                    errors
                )

                if satuan_input not in UNIT_CONFIG:
                    errors.setdefault(
                        field_satuan,
                        "Satuan bahan tidak valid."
                    )
                continue

            # CEK BAHAN DUPLIKAT

            if bahan_id in bahan_dipilih:
                errors.setdefault(
                    field_bahan,
                    "Bahan yang sama tidak boleh dimasukkan dua kali."
                )
                jumlah_input = parse_quantity_collecting_errors(
                    jumlah_input,
                    "Jumlah bahan",
                    field_jumlah,
                    errors
                )
                if satuan_input not in UNIT_CONFIG:
                    errors.setdefault(
                        field_satuan,
                        "Satuan bahan tidak valid."
                    )
                continue

            bahan_dipilih.add(bahan_id)


            # VALIDASI KEPEMILIKAN BAHAN

            bahan = (
                BahanBaku.query
                .filter(
                    BahanBaku.id == bahan_id,
                    BahanBaku.user_id == current_user.id
                )
                .with_for_update()
                .first()
            )

            if not bahan or not bahan.is_active:
                errors.setdefault(
                    field_bahan,
                    "Bahan baku tidak ditemukan atau tidak aktif."
                )
                jumlah_input = parse_quantity_collecting_errors(
                    jumlah_input,
                    "Jumlah bahan",
                    field_jumlah,
                    errors
                )
                if satuan_input not in UNIT_CONFIG:
                    errors.setdefault(
                        field_satuan,
                        "Satuan bahan tidak valid."
                    )
                continue


            # VALIDASI JUMLAH

            jumlah_input = parse_quantity_collecting_errors(
                jumlah_input,
                f"Jumlah {bahan.nama}",
                field_jumlah,
                errors
            )


            # VALIDASI SATUAN

            if satuan_input not in UNIT_CONFIG:
                errors.setdefault(
                    field_satuan,
                    f"Satuan {bahan.nama} tidak valid."
                )
                continue

            unit = UNIT_CONFIG[satuan_input]

            if unit["base"] != bahan.satuan_dasar:
                errors.setdefault(
                    field_satuan,
                    f"Satuan {bahan.nama} tidak sesuai dengan satuan dasarnya."
                )


            # KONVERSI SATUAN

            # Contoh: 2 kg menjadi 2000 gram.

            faktor = unit["factor"]

            jumlah_dasar = (
                jumlah_input * faktor
            ).quantize(
                Decimal("0.001"),
                rounding=ROUND_HALF_UP
            )


            # CEK STOK

            stok_tersedia = Decimal(
                str(bahan.stok or 0)
            )

            if jumlah_dasar > stok_tersedia:

                stok_tampil = format(
                    stok_tersedia.normalize(),
                    "f"
                )

                errors.setdefault(
                    field_jumlah,
                    f"Stok {bahan.nama} tidak mencukupi. "
                    f"Stok tersedia: {stok_tampil} "
                    f"{bahan.satuan_dasar}."
                )


            # HARGA RATA-RATA BAHAN

            harga_rata = Decimal(
                str(bahan.harga_rata_rata or 0)
            )

            if harga_rata <= 0:
                errors.setdefault(
                    field_bahan,
                    f"Harga rata-rata {bahan.nama} belum tersedia."
                )

            if len(errors) > row_error_count:
                continue


            # SUBTOTAL BAHAN

            subtotal = round_money(
                jumlah_dasar * harga_rata
            )

            bahan_terpakai.append({

                "bahan": bahan,

                "jumlah_input": jumlah_input,

                "satuan_input": satuan_input,

                "faktor": faktor,

                "jumlah_dasar": jumlah_dasar,

                "harga_rata": harga_rata,

                "subtotal": subtotal

            })

            total_biaya_bahan += subtotal


        if errors:
            db.session.rollback()
            return render_form(
                bahan_list,
                form_data=request.form,
                errors=errors
            )

        total_biaya_bahan = round_money(
            total_biaya_bahan
        )

        biaya_tenaga = round_money(
            biaya_tenaga
        )

        biaya_overhead = round_money(
            biaya_overhead
        )

        total_biaya = (
            total_biaya_bahan
            + biaya_tenaga
            + biaya_overhead
        )

        # HPP per unit

        hpp_per_unit = round_money(
            total_biaya / jumlah_hasil
        )


        # ==========================================
        # 7. MENCARI PRODUK MILIK USER
        # ==========================================

        produk = (
            Produk.query
            .filter(
                Produk.user_id == current_user.id,
                func.lower(Produk.nama) == nama_produk.lower()
            )
            .with_for_update()
            .first()
        )

        if produk:

            if produk.satuan_produk != satuan_produk:

                raise FieldValidationError(
                    "satuan_produk",
                    "Produk tersebut sudah terdaftar dengan satuan hasil yang berbeda."
                )

            if not produk.is_active:

                produk.is_active = True

        else:

            # Produk baru otomatis dimiliki akun login.

            produk = Produk(
                user_id=current_user.id,

                nama=nama_produk,

                satuan_produk=satuan_produk,

                harga_jual=Decimal("0"),

                stok=Decimal("0"),

                hpp_rata_rata=Decimal("0"),

                is_active=True
            )

            db.session.add(produk)

            db.session.flush()


        # ==========================================
        # 8. MEMBUAT NOMOR PRODUKSI
        # ==========================================

        nomor_produksi = (
            "PRD-"
            + date.today().strftime("%Y%m%d")
            + "-"
            + uuid4().hex[:6].upper()
        )


        # ==========================================
        # 9. SIMPAN TRANSAKSI PRODUKSI
        # ==========================================

        produksi = Produksi(

            user_id=current_user.id,

            nomor_produksi=nomor_produksi,

            produk_id=produk.id,

            tanggal=date.today(),

            jumlah_hasil=jumlah_hasil,

            total_biaya_bahan=total_biaya_bahan,

            total_biaya_tenaga_kerja=biaya_tenaga,

            total_biaya_overhead=biaya_overhead,

            total_biaya_produksi=total_biaya,

            hpp_per_unit=hpp_per_unit,

            status="selesai"

        )

        db.session.add(produksi)

        db.session.flush()


        # ==========================================
        # 10. DETAIL BAHAN PRODUKSI
        # ==========================================

        for item in bahan_terpakai:

            bahan = item["bahan"]

            detail = DetailProduksi(

                produksi_id=produksi.id,

                bahan_baku_id=bahan.id,

                nama_bahan=bahan.nama,

                jumlah_input=item["jumlah_input"],

                satuan_input=item["satuan_input"],

                faktor_konversi=item["faktor"],

                jumlah_dasar=item["jumlah_dasar"],

                harga_per_satuan_dasar=item["harga_rata"],

                subtotal=item["subtotal"]

            )

            db.session.add(detail)

            # Kurangi stok hanya dari bahan milik user.

            bahan.stok = (
                Decimal(str(bahan.stok or 0))
                - item["jumlah_dasar"]
            )


        # ==========================================
        # 11. DETAIL BIAYA PRODUKSI
        # ==========================================

        if biaya_tenaga > 0:

            db.session.add(
                BiayaProduksi(
                    produksi_id=produksi.id,

                    jenis_biaya="tenaga_kerja",

                    keterangan="Biaya tenaga kerja",

                    nominal=biaya_tenaga
                )
            )

        if biaya_overhead > 0:

            db.session.add(
                BiayaProduksi(
                    produksi_id=produksi.id,

                    jenis_biaya="overhead",

                    keterangan="Biaya overhead produksi",

                    nominal=biaya_overhead
                )
            )


        # ==========================================
        # 12. PERBARUI PERSEDIAAN PRODUK
        # ==========================================

        stok_lama = Decimal(
            str(produk.stok or 0)
        )

        hpp_lama = Decimal(
            str(produk.hpp_rata_rata or 0)
        )

        # Tidak ada konversi satuan pada stok produk.
        # 30 pcs akan menambah stok sebanyak 30 pcs.

        stok_baru = stok_lama + jumlah_hasil

        nilai_persediaan_lama = (
            stok_lama * hpp_lama
        )

        nilai_persediaan_baru = (
            nilai_persediaan_lama + total_biaya
        )

        produk.hpp_rata_rata = round_money(
            nilai_persediaan_baru / stok_baru
        )

        produk.stok = stok_baru


        # ==========================================
        # 13. SIMPAN KE DATABASE
        # ==========================================

        db.session.commit()

        flash(
            "Produksi berhasil disimpan dan HPP berhasil dihitung!",
            "success"
        )

        return redirect(
            url_for(
                "produksi.detail",
                id=produksi.id
            )
        )


    # ==========================================
    # PENANGANAN VALIDASI
    # ==========================================

    except FieldValidationError as e:

        db.session.rollback()

        return render_form(
            bahan_list,

            form_data=request.form,

            errors={
                e.field: str(e)
            }
        )


    except ValueError as e:

        db.session.rollback()

        return render_form(
            bahan_list,

            form_data=request.form,

            errors={
                "_form": str(e)
            }
        )


    except TypeError as e:

        db.session.rollback()

        return render_form(
            bahan_list,

            form_data=request.form,

            errors={
                "_form": "Format data produksi tidak valid. Periksa kembali data yang dimasukkan."
            }
        )


    except IntegrityError:

        db.session.rollback()

        return render_form(
            bahan_list,

            form_data=request.form,

            errors={
                "_form": "Data produksi gagal disimpan. Silakan periksa kembali data yang dimasukkan."
            }
        )


    except Exception:

        db.session.rollback()

        raise


# DETAIL HASIL HPP

@produksi_bp.route("/detail/<int:id>")
@login_required
def detail(id):

    # Hanya pemilik transaksi yang dapat melihat detail.

    produksi = get_produksi_milik_user(id)

    return render_template(
        "produksi/detail.html",
        produksi=produksi
    )