
import smtplib
import ssl
import html

from email.message import EmailMessage

from flask import current_app


# ==========================================
# MEMBANGUN PESAN EMAIL
# ==========================================

def build_otp_email(
    recipient,
    code,
    purpose
):

    purpose_text = {
        "register": "Pendaftaran Akun",
        "change_email": "Perubahan Email"
    }.get(
        purpose,
        "Verifikasi Email"
    )

    message = EmailMessage()

    message["Subject"] = (
        f"Kode Verifikasi {purpose_text} - HPP UMKM"
    )

    message["From"] = (
        current_app.config.get("MAIL_DEFAULT_SENDER")
        or current_app.config.get("MAIL_USERNAME")
    )

    message["To"] = recipient

    message.set_content(
        f"""
Halo,

Kami menerima permintaan {purpose_text.lower()}
pada aplikasi HPP UMKM.

Kode verifikasi kamu:

{code}

Kode ini berlaku selama 5 menit.

Jangan berikan kode ini kepada siapa pun.

Apabila kamu tidak merasa melakukan permintaan ini,
abaikan email ini.

Terima kasih.
Tim HPP UMKM
        """.strip()
    )

    safe_code = html.escape(code)

    message.add_alternative(
        f"""
        <!DOCTYPE html>
        <html lang="id">
        <body style="
            margin:0;
            padding:30px;
            background:#f4f7fb;
            font-family:Arial,sans-serif;
            color:#172033;
        ">

            <div style="
                max-width:480px;
                margin:auto;
                padding:30px;
                background:white;
                border-radius:15px;
                border:1px solid #e5eaf2;
            ">

                <h2 style="margin-top:0;">
                    Verifikasi Email
                </h2>

                <p>
                    Halo, kami menerima permintaan
                    {html.escape(purpose_text.lower())}
                    pada aplikasi HPP UMKM.
                </p>

                <p>
                    Berikut kode verifikasi kamu:
                </p>

                <div style="
                    padding:20px;
                    margin:22px 0;
                    text-align:center;
                    background:#eff6ff;
                    border-radius:12px;
                    color:#2563eb;
                    font-size:30px;
                    font-weight:bold;
                    letter-spacing:8px;
                ">
                    {safe_code}
                </div>

                <p>
                    Kode ini berlaku selama
                    <strong>5 menit</strong>.
                </p>

                <p style="
                    color:#64748b;
                    font-size:13px;
                ">
                    Jangan berikan kode ini kepada siapa pun.
                    Apabila kamu tidak merasa melakukan
                    permintaan ini, abaikan email ini.
                </p>

                <hr style="border:0;border-top:1px solid #e5eaf2;">

                <p style="
                    color:#94a3b8;
                    font-size:12px;
                ">
                    Tim HPP UMKM
                </p>

            </div>

        </body>
        </html>
        """,
        subtype="html"
    )

    return message


# ==========================================
# MENGIRIM EMAIL OTP
# ==========================================

def send_otp_email(
    recipient,
    code,
    purpose
):

    config = current_app.config

    server = config.get(
        "MAIL_SERVER"
    )

    port = config.get(
        "MAIL_PORT"
    )

    username = config.get(
        "MAIL_USERNAME"
    )

    password = config.get(
        "MAIL_PASSWORD"
    )

    use_tls = config.get(
        "MAIL_USE_TLS",
        True
    )

    use_ssl = config.get(
        "MAIL_USE_SSL",
        False
    )

    timeout = config.get(
        "MAIL_TIMEOUT",
        20
    )

    sender = (
        config.get("MAIL_DEFAULT_SENDER")
        or username
    )

    if not all([
        server,
        port,
        username,
        password,
        sender,
        recipient
    ]):

        raise RuntimeError(
            "Konfigurasi email SMTP belum lengkap."
        )

    if use_tls and use_ssl:

        raise RuntimeError(
            "SMTP TLS dan SSL tidak boleh aktif bersamaan."
        )

    message = build_otp_email(
        recipient,
        code,
        purpose
    )

    # ======================================
    # SMTP SSL
    # ======================================

    if use_ssl:

        with smtplib.SMTP_SSL(
            server,
            port,
            timeout=timeout,
            context=ssl.create_default_context()
        ) as smtp:

            smtp.login(
                username,
                password
            )

            smtp.send_message(message)

    # ======================================
    # SMTP TLS
    # ======================================

    else:

        with smtplib.SMTP(
            server,
            port,
            timeout=timeout
        ) as smtp:

            smtp.ehlo()

            if use_tls:

                smtp.starttls(
                    context=ssl.create_default_context()
                )

                smtp.ehlo()

            smtp.login(
                username,
                password
            )

            smtp.send_message(message)
