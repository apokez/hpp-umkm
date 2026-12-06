
from flask import Blueprint, render_template
from flask_login import current_user

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """
    Halaman utama publik aplikasi HPP UMKM.
    Pengunjung dapat melihat landing page sebelum login.
    """
    return render_template("landing/index.html")
