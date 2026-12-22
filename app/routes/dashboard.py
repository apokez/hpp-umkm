
from flask import Blueprint, render_template
from flask_login import login_required, current_user

from sqlalchemy import func, text

from datetime import date
from decimal import Decimal

from app.extensions import db

from app.models import (
    BahanBaku,
    Pembelian,
    Produk,
    Produksi,
    Penjualan,
    PengeluaranOperasional
)


dashboard_bp = Blueprint(
    "dashboard",
    __name__
)



def nilai_uang(value):

    return Decimal(str(value or 0))


def filter_user(query, model):

    """
    Membatasi seluruh query berdasarkan akun
    yang sedang login.
    """

    return query.filter(
        model.user_id == current_user.id
    )



@dashboard_bp.route("/dashboard")
@login_required
def index():

    today = date.today()

    awal_bulan = today.replace(day=1)


    total_bahan = (
        filter_user(
            db.session.query(
                func.count(BahanBaku.id)
            ),
            BahanBaku
        )
        .filter(
            BahanBaku.is_active.is_(True)
        )
        .scalar() or 0
    )


    total_produk = (
        filter_user(
            db.session.query(
                func.count(Produk.id)
            ),
            Produk
        )
        .filter(
            Produk.is_active.is_(True)
        )
        .scalar() or 0
    )


    total_produksi = (
        filter_user(
            db.session.query(
                func.count(Produksi.id)
            ),
            Produksi
        )
        .filter(
            Produksi.tanggal >= awal_bulan,
            Produksi.tanggal <= today
        )
        .scalar() or 0
    )


    total_biaya_produksi = nilai_uang(
        filter_user(
            db.session.query(
                func.coalesce(
                    func.sum(
                        Produksi.total_biaya_produksi
                    ),
                    0
                )
            ),
            Produksi
        )
        .filter(
            Produksi.tanggal >= awal_bulan,
            Produksi.tanggal <= today
        )
        .scalar()
    )


    total_pembelian = nilai_uang(
        filter_user(
            db.session.query(
                func.coalesce(
                    func.sum(Pembelian.total),
                    0
                )
            ),
            Pembelian
        )
        .filter(
            Pembelian.tanggal >= awal_bulan,
            Pembelian.tanggal <= today
        )
        .scalar()
    )


    jumlah_pembelian = (
        filter_user(
            db.session.query(
                func.count(Pembelian.id)
            ),
            Pembelian
        )
        .filter(
            Pembelian.tanggal >= awal_bulan,
            Pembelian.tanggal <= today
        )
        .scalar() or 0
    )


    pembelian_terbaru = (
        filter_user(
            Pembelian.query,
            Pembelian
        )
        .order_by(
            Pembelian.tanggal.desc(),
            Pembelian.id.desc()
        )
        .limit(5)
        .all()
    )


    total_penjualan = nilai_uang(
        filter_user(
            db.session.query(
                func.coalesce(
                    func.sum(Penjualan.total_bersih),
                    0
                )
            ),
            Penjualan
        )
        .filter(
            Penjualan.tanggal >= awal_bulan,
            Penjualan.tanggal <= today
        )
        .scalar()
    )


    total_hpp = nilai_uang(
        filter_user(
            db.session.query(
                func.coalesce(
                    func.sum(Penjualan.total_hpp),
                    0
                )
            ),
            Penjualan
        )
        .filter(
            Penjualan.tanggal >= awal_bulan,
            Penjualan.tanggal <= today
        )
        .scalar()
    )


    total_laba = nilai_uang(
        filter_user(
            db.session.query(
                func.coalesce(
                    func.sum(Penjualan.laba_kotor),
                    0
                )
            ),
            Penjualan
        )
        .filter(
            Penjualan.tanggal >= awal_bulan,
            Penjualan.tanggal <= today
        )
        .scalar()
    )


    jumlah_penjualan = (
        filter_user(
            db.session.query(
                func.count(Penjualan.id)
            ),
            Penjualan
        )
        .filter(
            Penjualan.tanggal >= awal_bulan,
            Penjualan.tanggal <= today
        )
        .scalar() or 0
    )


    penjualan_terbaru = (
        filter_user(
            Penjualan.query,
            Penjualan
        )
        .order_by(
            Penjualan.tanggal.desc(),
            Penjualan.id.desc()
        )
        .limit(5)
        .all()
    )


    total_pengeluaran = nilai_uang(
        filter_user(
            db.session.query(
                func.coalesce(
                    func.sum(
                        PengeluaranOperasional.nominal
                    ),
                    0
                )
            ),
            PengeluaranOperasional
        )
        .filter(
            PengeluaranOperasional.tanggal >= awal_bulan,
            PengeluaranOperasional.tanggal <= today
        )
        .scalar()
    )


    laba_bersih = (
        total_laba - total_pengeluaran
    )


    nama_bulan = [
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

    periode = (
        f"{nama_bulan[today.month - 1]} "
        f"{today.year}"
    )


    return render_template(

        "dashboard/index.html",

        total_bahan=total_bahan,

        total_produk=total_produk,

        total_produksi=total_produksi,

        total_biaya_produksi=total_biaya_produksi,

        total_pembelian=total_pembelian,

        jumlah_pembelian=jumlah_pembelian,

        pembelian_terbaru=pembelian_terbaru,

        total_penjualan=total_penjualan,

        total_hpp=total_hpp,

        total_laba=total_laba,

        jumlah_penjualan=jumlah_penjualan,

        penjualan_terbaru=penjualan_terbaru,

        total_pengeluaran=total_pengeluaran,

        laba_bersih=laba_bersih,

        periode=periode,

        tanggal_hari_ini=today.strftime("%d-%m-%Y")

    )



@dashboard_bp.route("/test-db")
@login_required
def test_database():

    try:

        db.session.execute(
            text("SELECT 1")
        )

        return "Koneksi MySQL berhasil!"

    except Exception as e:

        db.session.rollback()

        return (
            f"Koneksi MySQL gagal: {str(e)}",
            500
        )
