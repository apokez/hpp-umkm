
from datetime import date, timedelta
from calendar import monthrange
from decimal import Decimal

from app.models import (
    Pembelian,
    Penjualan,
    Produksi,
    PengeluaranOperasional
)


NAMA_BULAN = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember"
]


# ==========================================
# HELPER
# ==========================================

def nilai(value):

    return Decimal(str(value or 0))


def jumlahkan(data, field):

    return sum(
        (
            nilai(getattr(item, field))
            for item in data
        ),
        Decimal("0")
    )


# ==========================================
# MENENTUKAN PERIODE UTAMA
# ==========================================

def tentukan_periode(periode, tanggal_acuan):

    if periode == "mingguan":

        awal = tanggal_acuan - timedelta(
            days=tanggal_acuan.weekday()
        )

        akhir = awal + timedelta(days=6)

        label = (
            f"{awal.strftime('%d/%m/%Y')} - "
            f"{akhir.strftime('%d/%m/%Y')}"
        )

    elif periode == "bulanan":

        awal = tanggal_acuan.replace(day=1)

        hari_terakhir = monthrange(
            tanggal_acuan.year,
            tanggal_acuan.month
        )[1]

        akhir = tanggal_acuan.replace(
            day=hari_terakhir
        )

        label = (
            f"{NAMA_BULAN[tanggal_acuan.month - 1]} "
            f"{tanggal_acuan.year}"
        )

    elif periode == "tahunan":

        awal = date(
            tanggal_acuan.year,
            1,
            1
        )

        akhir = date(
            tanggal_acuan.year,
            12,
            31
        )

        label = str(tanggal_acuan.year)

    else:

        raise ValueError(
            "Periode laporan tidak valid."
        )

    return awal, akhir, label


# ==========================================
# NORMALISASI RENTANG DETAIL
# ==========================================

def normalisasi_rentang_detail(
    awal,
    akhir,
    detail_mulai=None,
    detail_selesai=None
):

    detail_mulai = detail_mulai or awal

    detail_selesai = detail_selesai or akhir

    # Batasi tanggal agar tidak melewati periode utama.

    if detail_mulai < awal:
        detail_mulai = awal

    if detail_selesai > akhir:
        detail_selesai = akhir

    # Jika rentang tidak valid, gunakan
    # seluruh periode utama.

    if detail_mulai > detail_selesai:

        detail_mulai = awal

        detail_selesai = akhir

    return detail_mulai, detail_selesai


# ==========================================
# MEMBUAT LAPORAN
# MULTI-USER
# ==========================================

def buat_laporan(
    user_id,
    periode,
    tanggal_acuan,
    detail_mulai=None,
    detail_selesai=None
):

    # ======================================
    # VALIDASI IDENTITAS PEMILIK
    # ======================================

    if user_id is None:

        raise ValueError(
            "ID pengguna diperlukan untuk membuat laporan."
        )

    # ======================================
    # MENENTUKAN PERIODE
    # ======================================

    awal, akhir, label = tentukan_periode(
        periode,
        tanggal_acuan
    )

    detail_mulai, detail_selesai = (
        normalisasi_rentang_detail(
            awal,
            akhir,
            detail_mulai,
            detail_selesai
        )
    )

    # ======================================
    # AMBIL DATA PEMBELIAN
    # HANYA MILIK USER LOGIN
    # ======================================

    pembelian_list = (
        Pembelian.query
        .filter(
            Pembelian.user_id == user_id,
            Pembelian.tanggal >= awal,
            Pembelian.tanggal <= akhir
        )
        .order_by(
            Pembelian.tanggal.asc()
        )
        .all()
    )

    # ======================================
    # AMBIL DATA PENJUALAN
    # HANYA MILIK USER LOGIN
    # ======================================

    penjualan_list = (
        Penjualan.query
        .filter(
            Penjualan.user_id == user_id,
            Penjualan.tanggal >= awal,
            Penjualan.tanggal <= akhir
        )
        .order_by(
            Penjualan.tanggal.asc()
        )
        .all()
    )

    # ======================================
    # AMBIL DATA PRODUKSI
    # HANYA MILIK USER LOGIN
    # ======================================

    produksi_list = (
        Produksi.query
        .filter(
            Produksi.user_id == user_id,
            Produksi.tanggal >= awal,
            Produksi.tanggal <= akhir
        )
        .order_by(
            Produksi.tanggal.asc()
        )
        .all()
    )

    # ======================================
    # AMBIL PENGELUARAN OPERASIONAL
    # HANYA MILIK USER LOGIN
    # ======================================

    pengeluaran_list = (
        PengeluaranOperasional.query
        .filter(
            PengeluaranOperasional.user_id == user_id,
            PengeluaranOperasional.tanggal >= awal,
            PengeluaranOperasional.tanggal <= akhir
        )
        .order_by(
            PengeluaranOperasional.tanggal.asc()
        )
        .all()
    )

    # ======================================
    # FILTER RENTANG TANGGAL DETAIL
    # ======================================

    def dalam_rentang(item):

        return (
            detail_mulai <= item.tanggal <= detail_selesai
        )

    detail_pembelian_list = [
        item
        for item in pembelian_list
        if dalam_rentang(item)
    ]

    detail_penjualan_list = [
        item
        for item in penjualan_list
        if dalam_rentang(item)
    ]

    detail_pengeluaran_list = [
        item
        for item in pengeluaran_list
        if dalam_rentang(item)
    ]

    # ======================================
    # RINGKASAN TOTAL PERIODE UTAMA
    # ======================================

    total_pembelian = jumlahkan(
        pembelian_list,
        "total"
    )

    total_penjualan = jumlahkan(
        penjualan_list,
        "total_bersih"
    )

    total_hpp_terjual = jumlahkan(
        penjualan_list,
        "total_hpp"
    )

    laba_kotor = jumlahkan(
        penjualan_list,
        "laba_kotor"
    )

    total_pengeluaran = jumlahkan(
        pengeluaran_list,
        "nominal"
    )

    total_biaya_produksi = jumlahkan(
        produksi_list,
        "total_biaya_produksi"
    )

    # Pembelian bahan baku tidak dikurangkan
    # kembali dari laba karena HPP sudah
    # memperhitungkan bahan yang digunakan.

    laba_bersih = (
        laba_kotor - total_pengeluaran
    )

    # ======================================
    # RINGKASAN ARUS KAS
    # ======================================

    kas_masuk = total_penjualan

    kas_keluar = (
        total_pembelian
        + total_pengeluaran
    )

    selisih_kas = (
        kas_masuk - kas_keluar
    )

    # ======================================
    # MEMBUAT KELOMPOK GRAFIK
    # ======================================

    kelompok_chart = {}

    if periode == "tahunan":

        for bulan in range(1, 13):

            key = (
                awal.year,
                bulan
            )

            kelompok_chart[key] = {

                "label": NAMA_BULAN[bulan - 1],

                "penjualan": Decimal("0"),

                "pembelian": Decimal("0"),

                "pengeluaran": Decimal("0"),

                "laba_kotor": Decimal("0")

            }

        def buat_key_chart(tanggal):

            return (
                tanggal.year,
                tanggal.month
            )

    else:

        tanggal_sekarang = awal

        while tanggal_sekarang <= akhir:

            kelompok_chart[tanggal_sekarang] = {

                "label": tanggal_sekarang.strftime("%d/%m"),

                "penjualan": Decimal("0"),

                "pembelian": Decimal("0"),

                "pengeluaran": Decimal("0"),

                "laba_kotor": Decimal("0")

            }

            tanggal_sekarang += timedelta(days=1)

        def buat_key_chart(tanggal):

            return tanggal

    # ======================================
    # DATA PENJUALAN UNTUK GRAFIK
    # ======================================

    for item in penjualan_list:

        key = buat_key_chart(item.tanggal)

        kelompok_chart[key]["penjualan"] += nilai(
            item.total_bersih
        )

        kelompok_chart[key]["laba_kotor"] += nilai(
            item.laba_kotor
        )

    # ======================================
    # DATA PEMBELIAN UNTUK GRAFIK
    # ======================================

    for item in pembelian_list:

        key = buat_key_chart(item.tanggal)

        kelompok_chart[key]["pembelian"] += nilai(
            item.total
        )

    # ======================================
    # DATA PENGELUARAN UNTUK GRAFIK
    # ======================================

    for item in pengeluaran_list:

        key = buat_key_chart(item.tanggal)

        kelompok_chart[key]["pengeluaran"] += nilai(
            item.nominal
        )

    # ======================================
    # DATA CHART
    # ======================================

    chart_labels = []

    chart_penjualan = []

    chart_pembelian = []

    chart_pengeluaran = []

    for row in kelompok_chart.values():

        chart_labels.append(
            row["label"]
        )

        chart_penjualan.append(
            float(row["penjualan"])
        )

        chart_pembelian.append(
            float(row["pembelian"])
        )

        chart_pengeluaran.append(
            float(row["pengeluaran"])
        )

    # ======================================
    # DETAIL REKAPITULASI
    # ======================================

    kelompok_detail = {}

    # Laporan tahunan dengan rentang detail
    # satu tahun penuh dikelompokkan per bulan.

    gunakan_kelompok_bulanan = (
        periode == "tahunan"
        and detail_mulai == awal
        and detail_selesai == akhir
    )

    def buat_key_detail(tanggal):

        if gunakan_kelompok_bulanan:

            return (
                tanggal.year,
                tanggal.month
            )

        return tanggal

    def siapkan_kelompok(tanggal):

        key = buat_key_detail(tanggal)

        if key not in kelompok_detail:

            if gunakan_kelompok_bulanan:

                label_detail = (
                    f"{NAMA_BULAN[tanggal.month - 1]} "
                    f"{tanggal.year}"
                )

            else:

                label_detail = tanggal.strftime(
                    "%d/%m/%Y"
                )

            kelompok_detail[key] = {

                "label": label_detail,

                "penjualan": Decimal("0"),

                "pembelian": Decimal("0"),

                "pengeluaran": Decimal("0"),

                "laba_kotor": Decimal("0")

            }

        return kelompok_detail[key]

    # ======================================
    # MASUKKAN PENJUALAN KE DETAIL
    # ======================================

    for item in detail_penjualan_list:

        row = siapkan_kelompok(
            item.tanggal
        )

        row["penjualan"] += nilai(
            item.total_bersih
        )

        row["laba_kotor"] += nilai(
            item.laba_kotor
        )

    # ======================================
    # MASUKKAN PEMBELIAN KE DETAIL
    # ======================================

    for item in detail_pembelian_list:

        row = siapkan_kelompok(
            item.tanggal
        )

        row["pembelian"] += nilai(
            item.total
        )

    # ======================================
    # MASUKKAN PENGELUARAN KE DETAIL
    # ======================================

    for item in detail_pengeluaran_list:

        row = siapkan_kelompok(
            item.tanggal
        )

        row["pengeluaran"] += nilai(
            item.nominal
        )

    # ======================================
    # MEMBUAT TABEL DETAIL
    # ======================================

    laporan_harian = []

    for key in sorted(
        kelompok_detail.keys()
    ):

        row = kelompok_detail[key]

        laba_bersih_periode = (
            row["laba_kotor"]
            - row["pengeluaran"]
        )

        laporan_harian.append({

            "label": row["label"],

            "penjualan": row["penjualan"],

            "pembelian": row["pembelian"],

            "pengeluaran": row["pengeluaran"],

            "laba_kotor": row["laba_kotor"],

            "laba_bersih": laba_bersih_periode

        })

    # ======================================
    # HASIL AKHIR
    # ======================================

    return {

        "periode": periode,

        "label_periode": label,

        "tanggal_mulai": awal,

        "tanggal_selesai": akhir,

        "detail_tanggal_mulai": detail_mulai,

        "detail_tanggal_selesai": detail_selesai,

        "detail_granularitas": (
            "bulanan"
            if gunakan_kelompok_bulanan
            else "harian"
        ),

        "total_pembelian": total_pembelian,

        "total_penjualan": total_penjualan,

        "total_hpp_terjual": total_hpp_terjual,

        "laba_kotor": laba_kotor,

        "total_pengeluaran": total_pengeluaran,

        "laba_bersih": laba_bersih,

        "total_biaya_produksi": total_biaya_produksi,

        "jumlah_transaksi": len(penjualan_list),

        "jumlah_pembelian": len(pembelian_list),

        "jumlah_pengeluaran": len(pengeluaran_list),

        "jumlah_produksi": len(produksi_list),

        "kas_masuk": kas_masuk,

        "kas_keluar": kas_keluar,

        "selisih_kas": selisih_kas,

        "pembelian_list": pembelian_list,

        "penjualan_list": penjualan_list,

        "produksi_list": produksi_list,

        "pengeluaran_list": pengeluaran_list,

        "detail_pembelian_list": detail_pembelian_list,

        "detail_penjualan_list": detail_penjualan_list,

        "detail_pengeluaran_list": detail_pengeluaran_list,

        "laporan_harian": laporan_harian,

        "chart_labels": chart_labels,

        "chart_penjualan": chart_penjualan,

        "chart_pembelian": chart_pembelian,

        "chart_pengeluaran": chart_pengeluaran

    }
