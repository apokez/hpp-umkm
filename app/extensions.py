
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager

db = SQLAlchemy()

migrate = Migrate()

login_manager = LoginManager()

# Halaman tujuan ketika pengguna belum login
login_manager.login_view = "auth.login"

# Pesan ketika pengguna mencoba membuka halaman terlindungi
login_manager.login_message = "Silakan login terlebih dahulu."

# Kategori pesan Flask Flash
login_manager.login_message_category = "warning"

# Perlindungan sesi pengguna
login_manager.session_protection = "strong"
