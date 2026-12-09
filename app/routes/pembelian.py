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
    BahanBaku,
    Pembelian,
    DetailPembelian,
    DetailProduksi
)


pembelian_bp = Blueprint(
    "pembelian",
    __name__,
    url_prefix="/pembelian"
)


# KONFIGURASI SATUAN

UNIT_CONFIG = {
    "g": {
        "label": "Gram (g)",
        "base": "g",
        "factor": Decimal("1")
    },

    "kg": {
        "label": "Kilogram (kg)",
        "base": "g",
        "factor": Decimal("1000")
    },

    "ml": {
        "label": "Mililiter (ml)",
        "base": "ml",
        "factor": Decimal("1")
    },

    "liter": {
        "label": "Liter (L)",
        "base": "ml",
        "factor": Decimal("1000")
    },

    "pcs": {
        "label": "Buah (pcs)",
        "base": "pcs",
        "factor": Decimal("1")
    }
}


# VALIDASI PER KOLOM

class FieldValidationError(ValueError):

    def __init__(self, field, message):
        self.field = field
        super().__init__(message)


# HELPER: RENDER FORM

def render_form(form_data=None, errors=None):

    return render_template(
        "pembelian/form.html",

        unit_config=UNIT_CONFIG,

        form_data=(
            form_data
            if form_data is not None
            else request.form
        ),

        errors=errors or {}
    )


# VALIDASI ANGKA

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


# GENERATE KODE BAHAN BAKU

def buat_kode_bahan(user_id, bahan_id):

    dasar = f"BB-{int(bahan_id):06d}"
    kode = dasar
    nomor = 1

    # Kode bahan unik untuk setiap user

    while BahanBaku.query.filter(
        BahanBaku.user_id == user_id,
        BahanBaku.kode == kode,
        BahanBaku.id != bahan_id
    ).first():

        kode = f"{dasar}-{nomor:02d}"
        nomor += 1

    return kode


# HELPER: MELENGKAPI KODE BAHAN

def pastikan_kode_bahan(bahan):

    if not bahan.kode or not bahan.kode.strip():

        bahan.kode = buat_kode_bahan(
            bahan.user_id,
            bahan.id
        )


# HELPER: MENGAMBIL PEMBELIAN MILIK USER

def get_pembelian_milik_user(id):

    return Pembelian.query.filter_by(
        id=id,
        user_id=current_user.id
    ).first_or_404()


# HELPER: MENGAMBIL BAHAN MILIK USER

def get_bahan_milik_user(id):

    return BahanBaku.query.filter_by(
        id=id,
        user_id=current_user.id
    ).first_or_404()


# HALAMAN RIWAYAT PEMBELIAN

@pembelian_bp.route("/")
@login_required
def index():

    keyword = request.args.get(
        "q",
        ""
    ).strip()

    # Hanya transaksi milik user login

    base_query = Pembelian.query.filter(
        Pembelian.user_id == current_user.id
    )

    query = base_query.join(
        Pembelian.details
    )

    if keyword:

        query = query.filter(
            or_(
                Pembelian.nomor_pembelian.ilike(
                    f"%{keyword}%"
                ),

                DetailPembelian.nama_bahan.ilike(
                    f"%{keyword}%"
                )
            )
        )

    pembelian_list = (
        query
        .distinct()
        .order_by(
            Pembelian.tanggal.desc(),
            Pembelian.id.desc()
        )
        .all()
    )

    jumlah_transaksi = base_query.count()

    total_pembelian = (
        db.session.query(
            func.coalesce(
                func.sum(Pembelian.total),
                0
            )
        )
        .filter(
            Pembelian.user_id == current_user.id
        )
        .scalar()
    )

    return render_template(
        "pembelian/index.html",

        pembelian_list=pembelian_list,

        jumlah_transaksi=jumlah_transaksi,

        total_pembelian=total_pembelian,

        keyword=keyword
    )


# FORM TAMBAH PEMBELIAN

@pembelian_bp.route(
    "/tambah",
    methods=["GET", "POST"]
)
@login_required
def tambah():

    if request.method == "POST":

        nama_bahan = request.form.get(
            "nama_bahan",
            ""
        ).strip()

        satuan_input = request.form.get(
            "satuan",
            ""
        ).strip()

        catatan = request.form.get(
            "catatan",
            ""
        ).strip() or None

        try:

            # 1. VALIDASI NAMA BAHAN

            if not nama_bahan:

                raise FieldValidationError(
                    "nama_bahan",
                    "Nama bahan baku wajib diisi."
                )

            if len(nama_bahan) > 120:

                raise FieldValidationError(
                    "nama_bahan",
                    "Nama bahan maksimal 120 karakter."
                )

            # 2. VALIDASI SATUAN

            if satuan_input not in UNIT_CONFIG:

                raise FieldValidationError(
                    "satuan",
                    "Satuan pembelian tidak valid."
                )

            # 3. VALIDASI JUMLAH

            jumlah_input = parse_decimal(
                request.form.get("jumlah"),
                "Jumlah pembelian",
                "jumlah"
            )

            if jumlah_input <= 0:

                raise FieldValidationError(
                    "jumlah",
                    "Jumlah pembelian harus lebih dari 0."
                )

            if jumlah_input != jumlah_input.quantize(
                Decimal("0.001")
            ):

                raise FieldValidationError(
                    "jumlah",
                    "Jumlah maksimal menggunakan 3 angka desimal."
                )

            # 4. VALIDASI HARGA

            harga_total = parse_decimal(
                request.form.get("harga_total"),
                "Harga pembelian",
                "harga_total"
            )

            if harga_total <= 0:

                raise FieldValidationError(
                    "harga_total",
                    "Harga pembelian harus lebih dari 0."
                )

            if harga_total != harga_total.quantize(
                Decimal("0.01")
            ):

                raise FieldValidationError(
                    "harga_total",
                    "Harga pembelian maksimal 2 angka desimal."
                )

            # 5. VALIDASI CATATAN

            if catatan and len(catatan) > 500:

                raise FieldValidationError(
                    "catatan",
                    "Catatan maksimal 500 karakter."
                )

            # 6. KONVERSI SATUAN

            unit = UNIT_CONFIG[satuan_input]

            satuan_dasar = unit["base"]

            faktor_konversi = unit["factor"]

            jumlah_dasar = (
                jumlah_input * faktor_konversi
            ).quantize(
                Decimal("0.001"),
                rounding=ROUND_HALF_UP
            )

            # 7. CARI BAHAN MILIK USER

            bahan = (
                BahanBaku.query
                .filter(
                    BahanBaku.user_id == current_user.id,

                    func.lower(BahanBaku.nama)
                    == nama_bahan.lower()
                )
                .first()
            )

            # 8. JIKA BAHAN SUDAH ADA

            if bahan:

                if bahan.satuan_dasar != satuan_dasar:

                    raise FieldValidationError(
                        "satuan",
                        "Bahan dengan nama tersebut sudah terdaftar menggunakan satuan dasar yang berbeda."
                    )

                # Lengkapi kode bahan lama apabila kosong

                pastikan_kode_bahan(bahan)

                # Pembelian baru mengaktifkan kembali bahan

                if not bahan.is_active:

                    bahan.is_active = True

            # 9. JIKA BAHAN BELUM ADA

            else:

                bahan = BahanBaku(
                    user_id=current_user.id,

                    kode=None,

                    nama=nama_bahan,

                    kategori=None,

                    satuan_dasar=satuan_dasar,

                    stok=Decimal("0"),

                    stok_minimum=Decimal("0"),

                    harga_rata_rata=Decimal("0"),

                    is_active=True
                )

                db.session.add(bahan)

                # Membuat ID terlebih dahulu

                db.session.flush()

                # Kode bahan dibuat setelah ID tersedia

                bahan.kode = buat_kode_bahan(
                    current_user.id,
                    bahan.id
                )

            # 10. HITUNG STOK DAN HARGA RATA-RATA

            stok_lama = Decimal(
                str(bahan.stok or 0)
            )

            harga_lama = Decimal(
                str(bahan.harga_rata_rata or 0)
            )

            stok_baru = stok_lama + jumlah_dasar

            if stok_baru <= 0:

                raise FieldValidationError(
                    "jumlah",
                    "Jumlah stok setelah pembelian tidak valid."
                )

            total_nilai_persediaan = (
                stok_lama * harga_lama
            ) + harga_total

            harga_rata_rata_baru = (
                total_nilai_persediaan / stok_baru
            ).quantize(
                Decimal("0.000001"),
                rounding=ROUND_HALF_UP
            )

            harga_per_satuan = (
                harga_total / jumlah_input
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

            bahan.stok = stok_baru

            bahan.harga_rata_rata = harga_rata_rata_baru

            # 11. BUAT NOMOR TRANSAKSI PEMBELIAN

            nomor_pembelian = (
                "PB-"
                + date.today().strftime("%Y%m%d")
                + "-"
                + uuid4().hex[:6].upper()
            )

            # 12. SIMPAN TRANSAKSI PEMBELIAN

            pembelian = Pembelian(
                user_id=current_user.id,

                nomor_pembelian=nomor_pembelian,

                tanggal=date.today(),

                status_pembayaran="lunas",

                metode_pembayaran="tunai",

                total=harga_total,

                catatan=catatan
            )

            db.session.add(pembelian)

            db.session.flush()

            # 13. SIMPAN DETAIL PEMBELIAN

            detail = DetailPembelian(
                pembelian_id=pembelian.id,

                bahan_baku_id=bahan.id,

                nama_bahan=bahan.nama,

                jumlah_input=jumlah_input,

                satuan_input=satuan_input,

                faktor_konversi=faktor_konversi,

                jumlah_dasar=jumlah_dasar,

                harga_per_satuan=harga_per_satuan,

                subtotal=harga_total
            )

            db.session.add(detail)

            # 14. SIMPAN SEMUA PERUBAHAN

            db.session.commit()

            flash(
                f"Pembelian berhasil disimpan. Kode bahan: {bahan.kode}.",
                "success"
            )

            return redirect(
                url_for("pembelian.index")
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
                    "_form": "Data pembelian gagal disimpan. Periksa kembali data yang dimasukkan."
                }
            )

        except Exception:

            db.session.rollback()

            raise

    return render_form()


# HAPUS TRANSAKSI PEMBELIAN

@pembelian_bp.route(
    "/hapus/<int:id>",
    methods=["POST"]
)
@login_required
def hapus(id):

    pembelian = get_pembelian_milik_user(id)

    details = list(pembelian.details)

    if not details:

        flash(
            "Transaksi tidak memiliki detail pembelian.",
            "warning"
        )

        return redirect(
            url_for("pembelian.index")
        )

    # KELOMPOKKAN JUMLAH BAHAN

    bahan_cache = {}

    jumlah_per_bahan = {}

    for detail in details:

        bahan_id = detail.bahan_baku_id

        if bahan_id not in bahan_cache:

            bahan_cache[bahan_id] = get_bahan_milik_user(
                bahan_id
            )

        jumlah = Decimal(
            str(detail.jumlah_dasar or 0)
        )

        jumlah_per_bahan[bahan_id] = (
            jumlah_per_bahan.get(
                bahan_id,
                Decimal("0")
            ) + jumlah
        )

    # VALIDASI PENGHAPUSAN

    for bahan_id, jumlah_dihapus in jumlah_per_bahan.items():

        bahan = bahan_cache[bahan_id]

        sudah_dipakai = (
            db.session.query(DetailProduksi.id)
            .filter_by(
                bahan_baku_id=bahan.id
            )
            .first()
        )

        if sudah_dipakai:

            flash(
                f"Pembelian tidak dapat dihapus karena {bahan.nama} sudah digunakan dalam produksi.",
                "warning"
            )

            return redirect(
                url_for("pembelian.index")
            )

        stok_sekarang = Decimal(
            str(bahan.stok or 0)
        )

        if stok_sekarang < jumlah_dihapus:

            flash(
                f"Stok {bahan.nama} tidak cukup untuk membatalkan pembelian ini.",
                "danger"
            )

            return redirect(
                url_for("pembelian.index")
            )

    # KOREKSI STOK DAN HARGA RATA-RATA

    for bahan_id, jumlah_dihapus in jumlah_per_bahan.items():

        bahan = bahan_cache[bahan_id]

        stok_sekarang = Decimal(
            str(bahan.stok or 0)
        )

        bahan.stok = stok_sekarang - jumlah_dihapus

        hasil = (
            db.session.query(
                func.coalesce(
                    func.sum(DetailPembelian.jumlah_dasar),
                    0
                ),

                func.coalesce(
                    func.sum(DetailPembelian.subtotal),
                    0
                )
            )
            .join(
                Pembelian,
                DetailPembelian.pembelian_id == Pembelian.id
            )
            .filter(
                DetailPembelian.bahan_baku_id == bahan.id,

                Pembelian.user_id == current_user.id,

                Pembelian.id != pembelian.id
            )
            .one()
        )

        sisa_stok = Decimal(
            str(hasil[0])
        )

        sisa_nilai = Decimal(
            str(hasil[1])
        )

        if sisa_stok > 0:

            bahan.harga_rata_rata = (
                sisa_nilai / sisa_stok
            ).quantize(
                Decimal("0.000001"),
                rounding=ROUND_HALF_UP
            )

        else:

            bahan.harga_rata_rata = Decimal("0")

    # HAPUS TRANSAKSI

    db.session.delete(pembelian)

    db.session.commit()

    flash(
        "Pembelian berhasil dihapus dan stok berhasil dikoreksi.",
        "success"
    )

    return redirect(
        url_for("pembelian.index")
    )