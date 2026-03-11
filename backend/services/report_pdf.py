from pathlib import Path
from fpdf import FPDF
from config import REPORT_DIR


def generate_pdf_report(audit_id, kpis, menu, pricing, trends):
    output = REPORT_DIR / f"audit_{audit_id}.pdf"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 20)
    pdf.cell(0, 10, "Audit GastroVision AI", ln=True)
    pdf.ln(10)

    pdf.set_font("Arial", "", 14)
    pdf.cell(0, 10, "Top Produits :", ln=True)
    for k, v in kpis["top_products"].items():
        pdf.cell(0, 8, f"- {k} : {v} ventes", ln=True)

    pdf.ln(10)
    pdf.cell(0, 10, f"Chiffre d'affaires total : {kpis['total_revenue']} MAD", ln=True)
    pdf.cell(0, 10, f"Ticket moyen : {kpis['avg_ticket']} MAD", ln=True)

    pdf.output(str(output))
    return output
