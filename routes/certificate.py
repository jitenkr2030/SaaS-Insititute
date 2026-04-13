from flask import Blueprint, send_file
from fpdf import FPDF

cert_bp = Blueprint("cert", __name__)

@cert_bp.route("/certificate/<name>")
def certificate(name):

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=20)

    pdf.cell(200, 20, txt="SaaS Institute Certificate", ln=True, align='C')
    pdf.cell(200, 20, txt=f"Certified: {name}", ln=True, align='C')

    file_path = f"/tmp/{name}_certificate.pdf"
    pdf.output(file_path)

    return send_file(file_path, as_attachment=True)
