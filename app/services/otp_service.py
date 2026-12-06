
import hashlib
import hmac
import secrets
import string

from flask import current_app


# ==========================================
# MEMBUAT KODE OTP
# ==========================================

def generate_otp():

    length = int(
        current_app.config.get(
            "OTP_LENGTH",
            6
        )
    )

    if length < 4 or length > 10:

        raise ValueError(
            "Panjang OTP tidak valid."
        )

    return "".join(
        secrets.choice(string.digits)
        for _ in range(length)
    )


# ==========================================
# HASH OTP
# ==========================================

def hash_otp(
    code,
    purpose,
    email
):

    secret = current_app.config[
        "SECRET_KEY"
    ]

    payload = (
        f"{purpose}:"
        f"{email.strip().lower()}:"
        f"{code}"
    )

    return hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


# ==========================================
# VERIFIKASI OTP
# ==========================================

def verify_otp(
    code,
    otp_hash,
    purpose,
    email
):

    if not code or not otp_hash:

        return False

    generated_hash = hash_otp(
        code,
        purpose,
        email
    )

    return hmac.compare_digest(
        generated_hash,
        otp_hash
    )
