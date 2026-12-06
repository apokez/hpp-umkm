
from flask import (
    Blueprint,
    render_template,
    request,
    send_file
)

from flask_login import login_required, current_user

from datetime import date
from io import BytesIO

from app.services.laporan_service import (
    buat_laporan,
    tentukan_periode
)


laporan_bp = Blueprint(
    "laporan",
    __name__,
    url_prefix="/laporan"
)


# FILTER PERIODE UTAMA

def ambil_filter():

    periode = request.args.get(
        "periode",
        "bulanan"
    )

    if periode not in [
        "mingguan",
        "bulanan",
        "tahunan"
    ]:

        periode = "bulanan"

    tanggal_input = request.args.get(
        "tanggal",
        ""
    )

    try:

        tanggal = (
            date.fromisoformat(tanggal_input)
            if tanggal_input
            else date.today()
        )

    except (ValueError, TypeError):

        tanggal = date.today()

    return periode, tanggal


# FILTER RENTANG TANGGAL DETAIL

def ambil_filter_detail(periode, tanggal):

    awal, akhir, _ = tentukan_periode(
        periode,
        tanggal
    )

    tanggal_mulai_input = request.args.get(
        "detail_mulai",
        ""
    )

    tanggal_selesai_input = request.args.get(
        "detail_selesai",
        ""
    )

    try:

        detail_mulai = (
            date.fromisoformat(tanggal_mulai_input)
            if tanggal_mulai_input
            else awal
        )

    except (ValueError, TypeError):

        detail_mulai = awal

    try:

        detail_selesai = (
            date.fromisoformat(tanggal_selesai_input)
            if tanggal_selesai_input
            else akhir
        )

    except (ValueError, TypeError):

        detail_selesai = akhir

    # Tukar tanggal apabila terbalik.

    if detail_mulai > detail_selesai:

        detail_mulai, detail_selesai = (
            detail_selesai,
            detail_mulai
        )

    # Jika seluruh rentang berada di luar periode utama,
    # gunakan seluruh periode utama.

    if (
        detail_mulai > akhir
        or detail_selesai < awal
    ):

        detail_mulai = awal

        detail_selesai = akhir

    else:

        detail_mulai = max(
            detail_mulai,
            awal
        )

        detail_selesai = min(
            detail_selesai,
            akhir
        )

    return detail_mulai, detail_selesai


# MENGAMBIL DATA LAPORAN
# BERDASARKAN AKUN LOGIN

def ambil_data_laporan():

    periode, tanggal = ambil_filter()

    detail_mulai, detail_selesai = (
        ambil_filter_detail(
            periode,
            tanggal
        )
    )

    # ID pemilik diambil dari akun yang sedang login.
    # Service akan menggunakan ID ini pada seluruh query.

    data = buat_laporan(
        current_user.id,
        periode,
        tanggal,
        detail_mulai,
        detail_selesai
    )

    return (
        data,
        periode,
        tanggal,
        detail_mulai,
        detail_selesai
    )


# HALAMAN LAPORAN

@laporan_bp.route("/")
@login_required
def index():

    (
        data,
        periode,
        tanggal,
        detail_mulai,
        detail_selesai
    ) = ambil_data_laporan()

    return render_template(
        "laporan/index.html",

        data=data,

        periode=periode,

        tanggal=tanggal.isoformat(),

        detail_mulai=detail_mulai.isoformat(),

        detail_selesai=detail_selesai.isoformat()
    )


# EKSPOR EXCEL

@laporan_bp.route("/export/excel")
@login_required
def export_excel():

    from openpyxl import Workbook

    from openpyxl.styles import (
        Font,
        PatternFill,
        Alignment
    )

    from openpyxl.utils import get_column_letter

    (
        data,
        periode,
        tanggal,
        detail_mulai,
        detail_selesai
    ) = ambil_data_laporan()

    workbook = Workbook()

    # SHEET RINGKASAN

    sheet = workbook.active

    sheet.title = "Ringkasan"

    sheet.append([
        "LAPORAN KEUANGAN HPP UMKM"
    ])

    sheet.append([
        "Periode",
        data["label_periode"]
    ])

    sheet.append([
        "Tanggal Mulai",
        data["tanggal_mulai"].strftime("%d/%m/%Y")
    ])

    sheet.append([
        "Tanggal Selesai",
        data["tanggal_selesai"].strftime("%d/%m/%Y")
    ])

    sheet.append([
        "Rentang Detail Rekapitulasi",
        (
            detail_mulai.strftime("%d/%m/%Y")
            + " - "
            + detail_selesai.strftime("%d/%m/%Y")
        )
    ])

    sheet.append([])

    sheet.append([
        "KETERANGAN",
        "NOMINAL"
    ])

    ringkasan = [

        [
            "Total Penjualan",
            data["total_penjualan"]
        ],

        [
            "HPP Produk Terjual",
            data["total_hpp_terjual"]
        ],

        [
            "Laba Kotor",
            data["laba_kotor"]
        ],

        [
            "Pembelian Bahan Baku",
            data["total_pembelian"]
        ],

        [
            "Pengeluaran Operasional",
            data["total_pengeluaran"]
        ],

        [
            "Laba Bersih",
            data["laba_bersih"]
        ],

        [
            "Selisih Kas Tercatat",
            data["selisih_kas"]
        ]

    ]

    for nama, nominal in ringkasan:

        sheet.append([
            nama,
            float(nominal)
        ])

    sheet.column_dimensions["A"].width = 35

    sheet.column_dimensions["B"].width = 30

    # SHEET REKAP PERIODE

    rekap = workbook.create_sheet(
        "Rekap Periode"
    )

    headers = [

        "Periode",

        "Penjualan",

        "Pembelian",

        "Pengeluaran",

        "Laba Kotor",

        "Laba Bersih"

    ]

    rekap.append(headers)

    for row in data["laporan_harian"]:

        rekap.append([

            row["label"],

            float(row["penjualan"]),

            float(row["pembelian"]),

            float(row["pengeluaran"]),

            float(row["laba_kotor"]),

            float(row["laba_bersih"])

        ])

    # SHEET DETAIL PEMBELIAN

    pembelian_sheet = workbook.create_sheet(
        "Pembelian"
    )

    pembelian_sheet.append([

        "Tanggal",

        "Nomor Transaksi",

        "Nama Bahan",

        "Jumlah",

        "Satuan",

        "Total Pembelian"

    ])

    for item in data["detail_pembelian_list"]:

        for detail in item.details:

            pembelian_sheet.append([

                item.tanggal.strftime("%d/%m/%Y"),

                item.nomor_pembelian,

                detail.nama_bahan,

                float(detail.jumlah_input),

                detail.satuan_input,

                float(detail.subtotal)

            ])

    # SHEET DETAIL PENJUALAN

    penjualan_sheet = workbook.create_sheet(
        "Penjualan"
    )

    penjualan_sheet.append([

        "Tanggal",

        "Nomor Transaksi",

        "Nama Produk",

        "Jumlah",

        "Harga Jual",

        "Total Penjualan",

        "HPP",

        "Laba Kotor"

    ])

    for item in data["detail_penjualan_list"]:

        for detail in item.details:

            penjualan_sheet.append([

                item.tanggal.strftime("%d/%m/%Y"),

                item.nomor_penjualan,

                detail.nama_produk,

                float(detail.jumlah),

                float(detail.harga_jual_satuan),

                float(detail.subtotal),

                float(detail.total_hpp),

                float(detail.laba_kotor)

            ])

    # SHEET PENGELUARAN

    pengeluaran_sheet = workbook.create_sheet(
        "Pengeluaran"
    )

    pengeluaran_sheet.append([

        "Tanggal",

        "Kategori",

        "Keterangan",

        "Metode Pembayaran",

        "Nominal"

    ])

    for item in data["detail_pengeluaran_list"]:

        pengeluaran_sheet.append([

            item.tanggal.strftime("%d/%m/%Y"),

            item.kategori,

            item.keterangan,

            item.metode_pembayaran,

            float(item.nominal)

        ])

    # FORMAT SELURUH SHEET

    for ws in workbook.worksheets:

        ws.freeze_panes = "A2"

        for cell in ws[1]:

            cell.font = Font(
                bold=True,
                color="FFFFFF"
            )

            cell.fill = PatternFill(
                "solid",
                fgColor="26364A"
            )

            cell.alignment = Alignment(
                horizontal="center"
            )

        for column in ws.columns:

            max_length = max(
                len(str(cell.value or ""))
                for cell in column
            )

            column_letter = get_column_letter(
                column[0].column
            )

            ws.column_dimensions[column_letter].width = min(
                max(max_length + 3, 15),
                35
            )

    output = BytesIO()

    workbook.save(output)

    output.seek(0)

    filename = (
        f"laporan_hpp_{periode}_"
        f"{tanggal.isoformat()}_"
        f"{detail_mulai.isoformat()}_"
        f"{detail_selesai.isoformat()}.xlsx"
    )

    return send_file(

        output,

        as_attachment=True,

        download_name=filename,

        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )

    )


# EKSPOR PDF

@laporan_bp.route("/export/pdf")
@login_required
def export_pdf():

    from reportlab.lib import colors

    from reportlab.lib.pagesizes import A4, landscape

    from reportlab.lib.styles import getSampleStyleSheet

    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle
    )

    (
        data,
        periode,
        tanggal,
        detail_mulai,
        detail_selesai
    ) = ambil_data_laporan()

    output = BytesIO()

    document = SimpleDocTemplate(

        output,

        pagesize=landscape(A4),

        rightMargin=30,

        leftMargin=30,

        topMargin=30,

        bottomMargin=30

    )

    styles = getSampleStyleSheet()

    story = []

    story.append(
        Paragraph(
            "LAPORAN KEUANGAN HPP UMKM",
            styles["Title"]
        )
    )

    story.append(
        Paragraph(
            f"Periode utama: {data['label_periode']}",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            (
                "Rentang detail: "
                f"{detail_mulai.strftime('%d/%m/%Y')} - "
                f"{detail_selesai.strftime('%d/%m/%Y')}"
            ),
            styles["Normal"]
        )
    )

    story.append(
        Spacer(1, 20)
    )

    # FORMAT RUPIAH

    def rupiah(value):

        return (
            "Rp "
            + f"{value:,.0f}".replace(",", ".")
        )

    # RINGKASAN

    summary_rows = [

        ["Keterangan", "Nominal"],

        [
            "Total Penjualan",
            rupiah(data["total_penjualan"])
        ],

        [
            "HPP Produk Terjual",
            rupiah(data["total_hpp_terjual"])
        ],

        [
            "Laba Kotor",
            rupiah(data["laba_kotor"])
        ],

        [
            "Pembelian Bahan Baku",
            rupiah(data["total_pembelian"])
        ],

        [
            "Pengeluaran Operasional",
            rupiah(data["total_pengeluaran"])
        ],

        [
            "Laba Bersih",
            rupiah(data["laba_bersih"])
        ],

        [
            "Selisih Kas Tercatat",
            rupiah(data["selisih_kas"])
        ]

    ]

    summary_table = Table(
        summary_rows,
        colWidths=[350, 180]
    )

    summary_table.setStyle(
        TableStyle([

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor("#26364A")
            ),

            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.HexColor("#DDE2E8")
            ),

            (
                "PADDING",
                (0, 0),
                (-1, -1),
                8
            ),

            (
                "BACKGROUND",
                (0, 6),
                (-1, 6),
                colors.HexColor("#EDF7E5")
            )

        ])
    )

    story.append(summary_table)

    story.append(
        Spacer(1, 25)
    )

    # REKAP DETAIL

    story.append(
        Paragraph(
            "Detail Rekapitulasi",
            styles["Heading2"]
        )
    )

    report_rows = [[

        "Periode",

        "Penjualan",

        "Pembelian",

        "Pengeluaran",

        "Laba Kotor",

        "Laba Bersih"

    ]]

    for row in data["laporan_harian"]:

        report_rows.append([

            row["label"],

            rupiah(row["penjualan"]),

            rupiah(row["pembelian"]),

            rupiah(row["pengeluaran"]),

            rupiah(row["laba_kotor"]),

            rupiah(row["laba_bersih"])

        ])

    table = Table(

        report_rows,

        colWidths=[
            65,
            105,
            105,
            105,
            105,
            105
        ],

        repeatRows=1

    )

    table.setStyle(
        TableStyle([

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor("#26364A")
            ),

            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white
            ),

            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),

            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                8
            ),

            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.4,
                colors.HexColor("#DDE2E8")
            ),

            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [
                    colors.white,
                    colors.HexColor("#F5F7FA")
                ]
            ),

            (
                "PADDING",
                (0, 0),
                (-1, -1),
                6
            )

        ])
    )

    story.append(table)

    story.append(
        Spacer(1, 15)
    )

    story.append(
        Paragraph(

            (
                "Catatan: Pembelian bahan baku ditampilkan sebagai "
                "pengeluaran kas dan tidak dikurangkan kembali dari laba. "
                "Laba bersih di atas adalah laba kotor dikurangi "
                "pengeluaran operasional yang dicatat di luar HPP."
            ),

            styles["Normal"]

        )
    )

    document.build(story)

    output.seek(0)

    filename = (
        f"laporan_hpp_{periode}_"
        f"{tanggal.isoformat()}_"
        f"{detail_mulai.isoformat()}_"
        f"{detail_selesai.isoformat()}.pdf"
    )

    return send_file(

        output,

        as_attachment=True,

        download_name=filename,

        mimetype="application/pdf"

    )
