from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP
)

from datetime import date
from uuid import uuid4

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import login_required, current_user

from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db

from app.models import (
    BahanBaku,
    Pembelian,
    DetailPembelian,
    DetailProduksi
)


# BLUEPRINT

bahan_baku_bp = Blueprint(
    "bahan_baku",
    __name__,
    url_prefix="/bahan-baku"
)


# KONFIGURASI SATUAN DASAR

SATUAN_VALID = {
    "g": "Gram (g)",
    "ml": "Mililiter (ml)",
    "pcs": "Pieces (pcs)"
}


# Satuan yang bisa digunakan untuk menambahkan stok
SATUAN_STOK = {
    "g": {
        "base": "g",
        "factor": Decimal("1")
    },

    "kg": {
        "base": "g",
        "factor": Decimal("1000")
    },

    "ml": {
        "base": "ml",
        "factor": Decimal("1")
    },

    "liter": {
        "base": "ml",
        "factor": Decimal("1000")
    },

    "pcs": {
        "base": "pcs",
        "factor": Decimal("1")
    }
}


# HELPER: VALIDASI PER KOLOM

class FieldValidationError(ValueError):

    def __init__(self, field, message):
        self.field = field
        super().__init__(message)


# HELPER: VALIDASI ANGKA

def parse_decimal(value, nama_field, field_name):

    try:
        hasil = Decimal(str(value).strip())

    except (
        InvalidOperation,
        ValueError,
        AttributeError,
        TypeError
    ):

        raise FieldValidationError(
            field_name,
            f"{nama_field} harus berupa angka nol atau lebih."
        )

    if not hasil.is_finite() or hasil < 0:

        raise FieldValidationError(
            field_name,
            f"{nama_field} harus berupa angka nol atau lebih."
        )

    return hasil


# HELPER: GENERATE KODE BAHAN

def buat_kode_bahan(user_id, bahan_id):

    dasar = f"BB-{int(bahan_id):06d}"

    kode = dasar
    nomor = 1

    while BahanBaku.query.filter(
        BahanBaku.user_id == user_id,
        BahanBaku.kode == kode,
        BahanBaku.id != bahan_id
    ).first():

        kode = f"{dasar}-{nomor:02d}"

        nomor += 1

    return kode


# HELPER: MELENGKAPI KODE BAHAN LAMA

def lengkapi_kode_bahan(user_id):

    bahan_tanpa_kode = BahanBaku.query.filter(
        BahanBaku.user_id == user_id,
        or_(
            BahanBaku.kode.is_(None),
            func.trim(BahanBaku.kode) == ""
        )
    ).order_by(
        BahanBaku.id.asc()
    ).all()

    if not bahan_tanpa_kode:
        return

    for bahan in bahan_tanpa_kode:

        bahan.kode = buat_kode_bahan(
            user_id,
            bahan.id
        )

    db.session.commit()


# HELPER: MENGAMBIL BAHAN MILIK USER

def get_bahan_milik_user(id):

    return BahanBaku.query.filter_by(
        id=id,
        user_id=current_user.id
    ).first_or_404()


# HELPER: RENDER FORM

def render_form(
    bahan=None,
    can_change_unit=True,
    form_data=None,
    errors=None
):

    return render_template(
        "bahan_baku/form.html",

        bahan=bahan,

        satuan_valid=SATUAN_VALID,
        satuan_stok=SATUAN_STOK,

        can_change_unit=can_change_unit,

        form_data=(
            form_data
            if form_data is not None
            else request.form
        ),

        errors=errors or {}
    )


# HELPER: CEK RIWAYAT BAHAN

def cek_riwayat_bahan(bahan_id):

    ada_riwayat_pembelian = (
        db.session.query(DetailPembelian.id)
        .filter_by(
            bahan_baku_id=bahan_id
        )
        .first()
        is not None
    )

    ada_riwayat_produksi = (
        db.session.query(DetailProduksi.id)
        .filter_by(
            bahan_baku_id=bahan_id
        )
        .first()
        is not None
    )

    return (
        ada_riwayat_pembelian,
        ada_riwayat_produksi
    )


# MENAMPILKAN DATA BAHAN BAKU

@bahan_baku_bp.route("/")
@login_required
def index():

    keyword = request.args.get(
        "q",
        ""
    ).strip()

    # LENGKAPI KODE DATA LAMA

    try:

        lengkapi_kode_bahan(
            current_user.id
        )

    except IntegrityError:

        db.session.rollback()

        flash(
            "Kode sebagian bahan lama gagal diperbarui. Silakan muat ulang halaman.",
            "warning"
        )

    # QUERY BAHAN MILIK USER

    base_query = BahanBaku.query.filter(
        BahanBaku.user_id == current_user.id
    )

    query = base_query

    if keyword:

        query = query.filter(
            or_(
                BahanBaku.nama.ilike(
                    f"%{keyword}%"
                ),

                BahanBaku.kode.ilike(
                    f"%{keyword}%"
                )
            )
        )

    # Bahan aktif dan nonaktif tetap ditampilkan

    bahan_baku = query.order_by(
        BahanBaku.is_active.desc(),
        BahanBaku.nama.asc()
    ).all()

    # TOTAL BAHAN AKTIF

    total_bahan = base_query.filter(
        BahanBaku.is_active.is_(True)
    ).count()

    # TOTAL BAHAN NONAKTIF

    total_nonaktif = base_query.filter(
        BahanBaku.is_active.is_(False)
    ).count()

    # STOK MENIPIS ATAU HABIS

    stok_menipis = base_query.filter(
        BahanBaku.is_active.is_(True),

        or_(
            BahanBaku.stok <= Decimal("0"),

            and_(
                BahanBaku.stok_minimum > Decimal("0"),
                BahanBaku.stok <= BahanBaku.stok_minimum
            )
        )
    ).count()

    # TOTAL STOK

    seluruh_bahan = base_query.all()

    total_stok = sum(
        (
            Decimal(str(bahan.stok or 0))
            for bahan in seluruh_bahan
        ),
        Decimal("0")
    )

    # RENDER HALAMAN

    return render_template(
        "bahan_baku/index.html",

        bahan_baku=bahan_baku,

        total_bahan=total_bahan,
        total_nonaktif=total_nonaktif,
        stok_menipis=stok_menipis,

        total_stok=total_stok,

        keyword=keyword
    )


# MENAMBAHKAN BAHAN BAKU

@bahan_baku_bp.route(
    "/tambah",
    methods=["GET", "POST"]
)
@login_required
def tambah():

    if request.method == "POST":

        nama = request.form.get(
            "nama",
            ""
        ).strip()

        kode = request.form.get(
            "kode",
            ""
        ).strip().upper() or None

        kategori = request.form.get(
            "kategori",
            ""
        ).strip() or None

        satuan_dasar = request.form.get(
            "satuan_dasar",
            ""
        ).strip()

        try:

            # VALIDASI STOK MINIMUM

            stok_minimum = parse_decimal(
                request.form.get(
                    "stok_minimum",
                    "0"
                ),
                "Stok minimum",
                "stok_minimum"
            )

            # VALIDASI NAMA

            if not nama:

                raise FieldValidationError(
                    "nama",
                    "Nama bahan baku wajib diisi."
                )

            if len(nama) > 120:

                raise FieldValidationError(
                    "nama",
                    "Nama bahan baku maksimal 120 karakter."
                )

            # VALIDASI KODE

            if kode and len(kode) > 30:

                raise FieldValidationError(
                    "kode",
                    "Kode bahan maksimal 30 karakter."
                )

            # VALIDASI KATEGORI

            if kategori and len(kategori) > 50:

                raise FieldValidationError(
                    "kategori",
                    "Kategori maksimal 50 karakter."
                )

            # VALIDASI SATUAN

            if satuan_dasar not in SATUAN_VALID:

                raise FieldValidationError(
                    "satuan_dasar",
                    "Satuan bahan baku tidak valid."
                )

            # CEK KODE DUPLIKAT

            if kode:

                kode_duplikat = BahanBaku.query.filter_by(
                    user_id=current_user.id,
                    kode=kode
                ).first()

                if kode_duplikat:

                    raise FieldValidationError(
                        "kode",
                        "Kode bahan baku sudah digunakan."
                    )

            # BUAT BAHAN

            bahan = BahanBaku(
                user_id=current_user.id,

                kode=kode,

                nama=nama,
                kategori=kategori,

                satuan_dasar=satuan_dasar,

                stok=Decimal("0"),
                stok_minimum=stok_minimum,

                harga_rata_rata=Decimal("0"),

                is_active=True
            )

            db.session.add(bahan)

            # Simpan sementara untuk mendapatkan ID

            db.session.flush()

            # Buat kode otomatis jika belum diisi

            if not bahan.kode:

                bahan.kode = buat_kode_bahan(
                    current_user.id,
                    bahan.id
                )

            db.session.commit()

            flash(
                f"Bahan baku berhasil ditambahkan dengan kode {bahan.kode}.",
                "success"
            )

            return redirect(
                url_for("bahan_baku.index")
            )

        except FieldValidationError as e:

            db.session.rollback()

            return render_form(
                form_data=request.form,
                errors={
                    e.field: str(e)
                }
            )

        except ValueError as e:

            db.session.rollback()

            return render_form(
                form_data=request.form,
                errors={
                    "_form": str(e)
                }
            )

        except IntegrityError:

            db.session.rollback()

            return render_form(
                form_data=request.form,
                errors={
                    "kode": "Data gagal disimpan. Periksa kembali kode bahan baku."
                }
            )

    return render_form()


# MENGEDIT BAHAN BAKU DAN MENAMBAH STOK

@bahan_baku_bp.route(
    "/edit/<int:id>",
    methods=["GET", "POST"]
)
@login_required
def edit(id):

    # AMBIL BAHAN MILIK USER

    bahan = get_bahan_milik_user(id)

    # CEK RIWAYAT

    (
        ada_riwayat_pembelian,
        ada_riwayat_produksi
    ) = cek_riwayat_bahan(id)

    can_change_unit = (
        not ada_riwayat_pembelian
        and not ada_riwayat_produksi
        and Decimal(str(bahan.stok or 0)) == 0
    )

    # PROSES POST

    if request.method == "POST":

        nama = request.form.get(
            "nama",
            ""
        ).strip()

        kode_input = request.form.get(
            "kode",
            ""
        ).strip().upper()

        kategori = request.form.get(
            "kategori",
            ""
        ).strip() or None

        satuan_dasar_input = request.form.get(
            "satuan_dasar",
            ""
        ).strip()

        jumlah_tambah_input = request.form.get(
            "jumlah_tambah",
            ""
        ).strip()

        satuan_tambah = request.form.get(
            "satuan_tambah",
            ""
        ).strip()

        harga_total_input = request.form.get(
            "harga_total_tambah",
            ""
        ).strip()

        try:

            # 1. VALIDASI NAMA

            if not nama:

                raise FieldValidationError(
                    "nama",
                    "Nama bahan baku wajib diisi."
                )

            if len(nama) > 120:

                raise FieldValidationError(
                    "nama",
                    "Nama bahan baku maksimal 120 karakter."
                )

            # 2. VALIDASI KODE

            if len(kode_input) > 30:

                raise FieldValidationError(
                    "kode",
                    "Kode bahan maksimal 30 karakter."
                )

            # 3. VALIDASI KATEGORI

            if kategori and len(kategori) > 50:

                raise FieldValidationError(
                    "kategori",
                    "Kategori maksimal 50 karakter."
                )

            # 4. VALIDASI STOK MINIMUM

            stok_minimum = parse_decimal(
                request.form.get(
                    "stok_minimum",
                    str(bahan.stok_minimum or 0)
                ),
                "Stok minimum",
                "stok_minimum"
            )

            # 5. PENENTUAN SATUAN DASAR

            if can_change_unit:

                if satuan_dasar_input:

                    if satuan_dasar_input not in SATUAN_VALID:

                        raise FieldValidationError(
                            "satuan_dasar",
                            "Satuan dasar tidak valid."
                        )

                    satuan_dasar = satuan_dasar_input

                else:

                    satuan_dasar = bahan.satuan_dasar

            else:

                # Satuan bahan yang sudah memiliki riwayat
                # transaksi atau stok tidak boleh diubah.

                satuan_dasar = bahan.satuan_dasar

            # 6. MENENTUKAN KODE

            kode = kode_input or bahan.kode

            if not kode:

                kode = buat_kode_bahan(
                    current_user.id,
                    bahan.id
                )

            # 7. CEK KODE DUPLIKAT

            kode_duplikat = BahanBaku.query.filter(
                BahanBaku.user_id == current_user.id,
                BahanBaku.kode == kode,
                BahanBaku.id != bahan.id
            ).first()

            if kode_duplikat:

                raise FieldValidationError(
                    "kode",
                    "Kode bahan baku sudah digunakan."
                )

            # 8. AMBIL STOK DAN HARGA LAMA

            stok_lama = Decimal(
                str(bahan.stok or 0)
            )

            harga_lama = Decimal(
                str(bahan.harga_rata_rata or 0)
            )

            # 9. VALIDASI JUMLAH TAMBAHAN

            jumlah_tambah = Decimal("0")

            if jumlah_tambah_input:

                jumlah_tambah = parse_decimal(
                    jumlah_tambah_input,
                    "Jumlah stok tambahan",
                    "jumlah_tambah"
                )

            if jumlah_tambah != jumlah_tambah.quantize(
                Decimal("0.001")
            ):

                raise FieldValidationError(
                    "jumlah_tambah",
                    "Jumlah stok maksimal menggunakan 3 angka desimal."
                )

            # 10. PROSES PENAMBAHAN STOK

            if jumlah_tambah > 0:

                # Validasi satuan penambahan

                if satuan_tambah not in SATUAN_STOK:

                    raise FieldValidationError(
                        "satuan_tambah",
                        "Satuan penambahan stok tidak valid."
                    )

                unit = SATUAN_STOK[satuan_tambah]

                if unit["base"] != bahan.satuan_dasar:

                    raise FieldValidationError(
                        "satuan_tambah",
                        "Satuan penambahan stok tidak sesuai dengan satuan dasar bahan."
                    )

                faktor_konversi = unit["factor"]

                # Konversi ke satuan dasar

                jumlah_dasar = (
                    jumlah_tambah * faktor_konversi
                ).quantize(
                    Decimal("0.001"),
                    rounding=ROUND_HALF_UP
                )

                if jumlah_dasar <= 0:

                    raise FieldValidationError(
                        "jumlah_tambah",
                        "Jumlah stok tambahan harus lebih dari nol."
                    )

                # VALIDASI TOTAL HARGA

                if not harga_total_input:

                    raise FieldValidationError(
                        "harga_total_tambah",
                        "Total harga pembelian wajib diisi ketika menambah stok."
                    )

                harga_total = parse_decimal(
                    harga_total_input,
                    "Total harga pembelian",
                    "harga_total_tambah"
                )

                if harga_total <= 0:

                    raise FieldValidationError(
                        "harga_total_tambah",
                        "Total harga pembelian harus lebih dari nol."
                    )

                harga_total_bulat = harga_total.quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )

                if harga_total != harga_total_bulat:

                    raise FieldValidationError(
                        "harga_total_tambah",
                        "Total harga pembelian maksimal menggunakan 2 angka desimal."
                    )

                harga_total = harga_total_bulat

                # VALIDASI HARGA LAMA

                if stok_lama > 0 and harga_lama <= 0:

                    raise FieldValidationError(
                        "harga_total_tambah",
                        "Harga rata-rata stok lama belum tersedia. Catat pembelian melalui menu Pembelian terlebih dahulu agar perhitungan HPP tetap akurat."
                    )

                # 11. HITUNG STOK BARU

                stok_baru = (
                    stok_lama + jumlah_dasar
                )

                # Nilai stok lama + nilai pembelian baru

                total_nilai_persediaan = (
                    stok_lama * harga_lama
                ) + harga_total

                # Harga rata-rata per satuan dasar

                harga_rata_rata_baru = (
                    total_nilai_persediaan / stok_baru
                ).quantize(
                    Decimal("0.000001"),
                    rounding=ROUND_HALF_UP
                )

                # Harga per satuan pembelian

                harga_per_satuan = (
                    harga_total / jumlah_tambah
                ).quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )

                # 12. BUAT NOMOR PEMBELIAN

                nomor_pembelian = (
                    "PB-"
                    + date.today().strftime("%Y%m%d")
                    + "-"
                    + uuid4().hex[:6].upper()
                )

                # 13. BUAT TRANSAKSI PEMBELIAN

                pembelian = Pembelian(
                    user_id=current_user.id,

                    nomor_pembelian=nomor_pembelian,

                    tanggal=date.today(),

                    status_pembayaran="lunas",

                    metode_pembayaran="tunai",

                    total=harga_total,

                    catatan=(
                        "Penambahan stok melalui halaman Edit Bahan Baku."
                    )
                )

                db.session.add(pembelian)

                # Simpan sementara agar memperoleh ID transaksi

                db.session.flush()

                # 14. BUAT DETAIL PEMBELIAN

                detail = DetailPembelian(
                    pembelian_id=pembelian.id,

                    bahan_baku_id=bahan.id,

                    nama_bahan=bahan.nama,

                    jumlah_input=jumlah_tambah,

                    satuan_input=satuan_tambah,

                    faktor_konversi=faktor_konversi,

                    jumlah_dasar=jumlah_dasar,

                    harga_per_satuan=harga_per_satuan,

                    subtotal=harga_total
                )

                db.session.add(detail)

                # 15. PERBARUI STOK DAN HARGA RATA-RATA

                bahan.stok = stok_baru

                bahan.harga_rata_rata = (
                    harga_rata_rata_baru
                )

                # Bahan yang ditambahkan stoknya diaktifkan kembali

                bahan.is_active = True

            elif harga_total_input:

                harga_tanpa_stok = parse_decimal(
                    harga_total_input,
                    "Total harga pembelian",
                    "harga_total_tambah"
                )

                if harga_tanpa_stok > 0:

                    raise FieldValidationError(
                        "jumlah_tambah",
                        "Masukkan jumlah stok apabila mengisi total harga pembelian."
                    )

            # 16. PERBARUI INFORMASI BAHAN

            bahan.nama = nama

            bahan.kode = kode

            bahan.kategori = kategori

            bahan.stok_minimum = stok_minimum

            bahan.satuan_dasar = satuan_dasar

            # 17. SIMPAN SEMUA PERUBAHAN

            db.session.commit()

            pesan = "Data bahan baku berhasil diperbarui."

            if jumlah_tambah > 0:

                pesan += (
                    f" Stok berhasil ditambahkan sebanyak "
                    f"{jumlah_tambah} {satuan_tambah}."
                )

            flash(
                pesan,
                "success"
            )

            return redirect(
                url_for("bahan_baku.index")
            )

        except FieldValidationError as e:

            db.session.rollback()

            return render_form(
                bahan,
                can_change_unit,

                form_data=request.form,

                errors={
                    e.field: str(e)
                }
            )

        except ValueError as e:

            db.session.rollback()

            return render_form(
                bahan,
                can_change_unit,

                form_data=request.form,

                errors={
                    "_form": str(e)
                }
            )

        except IntegrityError:

            db.session.rollback()

            return render_form(
                bahan,
                can_change_unit,

                form_data=request.form,

                errors={
                    "kode": "Data gagal disimpan. Periksa kembali kode bahan dan transaksi pembelian."
                }
            )

        except Exception:

            db.session.rollback()

            raise

    # TAMPILKAN FORM EDIT

    return render_form(
        bahan,
        can_change_unit
    )


# MENGHAPUS BAHAN BAKU

@bahan_baku_bp.route(
    "/hapus/<int:id>",
    methods=["POST"]
)
@login_required
def hapus(id):

    bahan = get_bahan_milik_user(id)

    # CEK RIWAYAT PEMBELIAN

    pembelian = (
        db.session.query(DetailPembelian.id)
        .filter_by(
            bahan_baku_id=bahan.id
        )
        .first()
    )

    # CEK RIWAYAT PRODUKSI

    produksi = (
        db.session.query(DetailProduksi.id)
        .filter_by(
            bahan_baku_id=bahan.id
        )
        .first()
    )

    if pembelian or produksi:

        flash(
            "Bahan baku tidak dapat dihapus karena sudah digunakan dalam transaksi. Nonaktifkan bahan jika tidak digunakan lagi.",
            "warning"
        )

        return redirect(
            url_for("bahan_baku.index")
        )

    # CEK STOK

    if Decimal(str(bahan.stok or 0)) != 0:

        flash(
            "Bahan baku tidak dapat dihapus karena masih memiliki stok.",
            "warning"
        )

        return redirect(
            url_for("bahan_baku.index")
        )

    # HAPUS DATA

    db.session.delete(bahan)

    db.session.commit()

    flash(
        "Bahan baku berhasil dihapus.",
        "success"
    )

    return redirect(
        url_for("bahan_baku.index")
    )


# MENGAKTIFKAN / MENONAKTIFKAN BAHAN

@bahan_baku_bp.route(
    "/nonaktif/<int:id>",
    methods=["POST"]
)
@login_required
def nonaktif(id):

    bahan = get_bahan_milik_user(id)

    bahan.is_active = not bahan.is_active

    db.session.commit()

    status = (
        "diaktifkan kembali"
        if bahan.is_active
        else "dinonaktifkan"
    )

    flash(
        f"Bahan baku berhasil {status}.",
        "success"
    )

    return redirect(
        url_for("bahan_baku.index")
    )