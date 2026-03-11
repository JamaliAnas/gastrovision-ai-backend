from pathlib import Path
from pptx import Presentation
from config import REPORT_DIR


def generate_ppt_report(audit_id, kpis, menu, pricing, trends):
    output = REPORT_DIR / f"audit_{audit_id}.pptx"

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Audit GastroVision AI"
    slide.placeholders[1].text = f"Top produits : {list(kpis['top_products'].keys())}"

    prs.save(str(output))
    return output
