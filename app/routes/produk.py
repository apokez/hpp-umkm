
from flask import (
    Blueprint,
    render_template,
    request
)

from flask_login import login_required, current_user

from sqlalchemy import or_

from app.models import Produk


produk_bp = Blueprint(
    "produk",
    __name__,
    url_prefix="/produk"
)


# MENAMPILKAN DAFTAR PRODUK

@produk_bp.route("/")
@login_required
def index():

    keyword = request.args.get(
        "q", ""
    ).strip()

    # Hanya mengambil produk milik akun login
    base_query = Produk.query.filter(
        Produk.user_id == current_user.id
    )

    query = base_query

    # PENCARIAN PRODUK

    if keyword:

        query = query.filter(
            or_(
                Produk.nama.ilike(f"%{keyword}%"),
                Produk.kode.ilike(f"%{keyword}%")
            )
        )

    # DAFTAR PRODUK

    produk_list = (
        query
        .order_by(Produk.nama.asc())
        .all()
    )

    # TOTAL PRODUK MILIK USER

    total_produk = base_query.count()

    # PRODUK AKTIF

    total_aktif = (
        base_query
        .filter(Produk.is_active.is_(True))
        .count()
    )

    # PRODUK NONAKTIF

    total_nonaktif = (
        base_query
        .filter(Produk.is_active.is_(False))
        .count()
    )

    # TAMPILKAN HALAMAN

    return render_template(
        "produk/index.html",

        produk_list=produk_list,

        total_produk=total_produk,

        total_aktif=total_aktif,

        total_nonaktif=total_nonaktif,

        keyword=keyword
    )
