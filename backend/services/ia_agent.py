from datetime import datetime, timezone
import uuid
from services.analysis import (
    load_sales,
    compute_kpis,
    menu_engineering_matrix,
    pricing_opportunities,
    trending_insights,
)
from services.audit_store import persist_audit
from services.report_pdf import generate_pdf_report
from services.report_ppt import generate_ppt_report
from services.storage import fetch_object, store_artifact


def run_audit_analysis(owner_id: str, object_key: str):
    source_path = fetch_object(object_key)
    df = load_sales(source_path)

    audit_id = str(uuid.uuid4())

    kpis = compute_kpis(df)
    menu = menu_engineering_matrix(df)
    pricing = pricing_opportunities(df)
    trends = trending_insights(df)

    pdf_path = generate_pdf_report(audit_id, kpis, menu, pricing, trends)
    ppt_path = generate_ppt_report(audit_id, kpis, menu, pricing, trends)

    pdf_key = store_artifact(pdf_path, owner_id, ".pdf")
    ppt_key = store_artifact(ppt_path, owner_id, ".pptx")

    pdf_path.unlink(missing_ok=True)
    ppt_path.unlink(missing_ok=True)

    created_at = datetime.now(timezone.utc)
    payload = {
        "id": audit_id,
        "status": "ready",
        "created_at": created_at.isoformat(),
        "kpis": kpis,
        "menu": menu,
        "pricing": pricing,
        "trends": trends,
    }
    return persist_audit(owner_id, payload, pdf_key, ppt_key, created_at)
