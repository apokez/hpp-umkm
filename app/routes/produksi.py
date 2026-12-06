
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


# FUNGSI BANTU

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

@produksi_bp.route("/tambah", methods=["GET", "POST"])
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

    if request.method == "GET":

        return render_template(
            "produksi/form.html",
            bahan_list=bahan_list
        )

    try:

        # DATA PRODUK

        nama_produk = request.form.get(
            "nama_produk", ""
        ).strip()

        satuan_produk = request.form.get(
            "satuan_produk", "pcs"
        ).strip().lower()

        if not nama_produk:

            raise ValueError(
                "Nama produk wajib diisi."
            )

        if len(nama_produk) > 120:

            raise ValueError(
                "Nama produk maksimal 120 karakter."
            )

        if satuan_produk not in SATUAN_PRODUK_VALID:

            raise ValueError(
                "Satuan produk tidak valid."
            )

        # JUMLAH HASIL PRODUKSI

        jumlah_hasil = parse_decimal(
            request.form.get("jumlah_hasil"),
            "Jumlah produk"
        )

        if jumlah_hasil <= 0:

            raise ValueError(
                "Jumlah produk harus lebih dari nol."
            )

        # Jumlah hasil harus bilangan bulat
        if jumlah_hasil != jumlah_hasil.to_integral_value():

            raise ValueError(
                "Jumlah hasil produk harus berupa bilangan bulat. "
                "Contoh: 30 pcs, bukan 30,5 pcs."
            )

        jumlah_hasil = jumlah_hasil.to_integral_value()

        # BIAYA TENAGA KERJA DAN OVERHEAD

        biaya_tenaga = parse_decimal(
            request.form.get("biaya_tenaga", "0"),
            "Biaya tenaga kerja"
        )

        biaya_overhead = parse_decimal(
            request.form.get("biaya_overhead", "0"),
            "Biaya overhead"
        )

        if biaya_tenaga < 0 or biaya_overhead < 0:

            raise ValueError(
                "Biaya produksi tidak boleh negatif."
            )

        if (
            biaya_tenaga != round_money(biaya_tenaga)
            or biaya_overhead != round_money(biaya_overhead)
        ):

            raise ValueError(
                "Nominal biaya maksimal menggunakan dua angka desimal."
            )

        # DATA BAHAN YANG DIGUNAKAN

        bahan_ids = request.form.getlist("bahan_id[]")

        jumlah_inputs = request.form.getlist("jumlah[]")

        satuan_inputs = request.form.getlist("satuan[]")

        if not bahan_ids:

            raise ValueError(
                "Tambahkan minimal satu bahan baku."
            )

        if not (
            len(bahan_ids)
            == len(jumlah_inputs)
            == len(satuan_inputs)
        ):

            raise ValueError(
                "Data bahan baku tidak lengkap."
            )

        bahan_terpakai = []

        bahan_dipilih = set()

        total_biaya_bahan = Decimal("0")

        # VALIDASI DAN KALKULASI BAHAN

        for bahan_id, jumlah_input, satuan_input in zip(
            bahan_ids,
            jumlah_inputs,
            satuan_inputs
        ):

            if not bahan_id:

                raise ValueError(
                    "Pilih bahan baku pada setiap baris."
                )

            try:

                bahan_id = int(bahan_id)

            except (ValueError, TypeError):

                raise ValueError(
                    "ID bahan baku tidak valid."
                )

            if bahan_id <= 0:

                raise ValueError(
                    "Bahan baku tidak valid."
                )

            if bahan_id in bahan_dipilih:

                raise ValueError(
                    "Bahan yang sama tidak boleh dimasukkan dua kali."
                )

            bahan_dipilih.add(bahan_id)

            # VALIDASI KEPEMILIKAN BAHAN

            # Bahan harus dimiliki akun yang login.
            # with_for_update membantu mengunci stok
            # selama proses produksi berlangsung.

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

                raise ValueError(
                    "Bahan baku tidak ditemukan atau tidak aktif."
                )

            # VALIDASI JUMLAH

            jumlah_input = parse_decimal(
                jumlah_input,
                f"Jumlah {bahan.nama}"
            )

            if jumlah_input <= 0:

                raise ValueError(
                    f"Jumlah {bahan.nama} harus lebih dari nol."
                )

            if jumlah_input != jumlah_input.quantize(
                Decimal("0.001")
            ):

                raise ValueError(
                    f"Jumlah {bahan.nama} maksimal 3 angka desimal."
                )

            # VALIDASI SATUAN

            if satuan_input not in UNIT_CONFIG:

                raise ValueError(
                    f"Satuan {bahan.nama} tidak valid."
                )

            unit = UNIT_CONFIG[satuan_input]

            if unit["base"] != bahan.satuan_dasar:

                raise ValueError(
                    f"Satuan {bahan.nama} tidak sesuai "
                    "dengan satuan dasarnya."
                )

            # Konversi hanya untuk bahan baku.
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

                raise ValueError(
                    f"Stok {bahan.nama} tidak mencukupi. "
                    f"Stok tersedia: {stok_tersedia} "
                    f"{bahan.satuan_dasar}."
                )

            # HARGA RATA-RATA BAHAN

            harga_rata = Decimal(
                str(bahan.harga_rata_rata or 0)
            )

            if harga_rata <= 0:

                raise ValueError(
                    f"Harga rata-rata {bahan.nama} belum tersedia."
                )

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

        # TOTAL BIAYA DAN HPP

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

        # MENCARI PRODUK MILIK USER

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

                raise ValueError(
                    "Produk tersebut sudah terdaftar "
                    "dengan satuan hasil yang berbeda."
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

        # MEMBUAT NOMOR PRODUKSI

        nomor_produksi = (
            "PRD-"
            + date.today().strftime("%Y%m%d")
            + "-"
            + uuid4().hex[:6].upper()
        )

        # SIMPAN TRANSAKSI PRODUKSI

        produksi = Produksi(

            # Pemilik transaksi
            user_id=current_user.id,

            nomor_produksi=nomor_produksi,

            produk_id=produk.id,

            tanggal=date.today(),

            # Jumlah hasil tetap dalam satuan produk.
            # 30 pcs tetap disimpan sebagai 30.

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

        # DETAIL BAHAN PRODUKSI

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

        # DETAIL BIAYA PRODUKSI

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

        # PERBARUI PERSEDIAAN PRODUK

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

        # SIMPAN KE DATABASE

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

    except (ValueError, TypeError) as e:

        db.session.rollback()

        flash(
            str(e),
            "danger"
        )

    except IntegrityError:

        db.session.rollback()

        flash(
            "Data produksi gagal disimpan. "
            "Silakan periksa kembali data yang dimasukkan.",
            "danger"
        )

    except Exception:

        db.session.rollback()

        raise

    return render_template(
        "produksi/form.html",
        bahan_list=bahan_list
    )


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
