from pathlib import Path
import textwrap
import pytest
from services.analysis import (
    load_sales,
    compute_kpis,
    menu_engineering_matrix,
    pricing_opportunities,
    trending_insights,
)


def write_csv(tmp_path: Path, content: str) -> Path:
    destination = tmp_path / "sales.csv"
    destination.write_text(textwrap.dedent(content).strip(), encoding="utf-8")
    return destination


def test_load_sales_accepts_aliases(tmp_path):
    csv = """
    product,quantity,price,date
    Latte,120,4.5,2025-01-01
    Tea,80,3.0,2025-01-01
    """
    path = write_csv(tmp_path, csv)
    df = load_sales(path)
    assert {"Produit", "Quantité", "Prix", "Date"}.issubset(df.columns)
    assert len(df) == 2


def test_load_sales_missing_column(tmp_path):
    csv = """
    product,quantity
    Latte,120
    """
    path = write_csv(tmp_path, csv)
    with pytest.raises(ValueError):
        load_sales(path)


def test_menu_pricing_trending_generate_dynamic_outputs(tmp_path):
    csv = """
    product,quantity,price,date
    Latte,120,4.5,2025-01-01
    Latte,80,4.5,2025-02-01
    Tea,70,3.0,2025-01-01
    Tea,20,3.0,2025-02-01
    Bowl,30,9.5,2025-01-15
    Bowl,60,9.5,2025-02-15
    """
    path = write_csv(tmp_path, csv)
    df = load_sales(path)

    kpis = compute_kpis(df)
    assert kpis["total_revenue"] > 0

    matrix = menu_engineering_matrix(df)
    assert any(matrix.values())

    pricing = pricing_opportunities(df)
    assert isinstance(pricing["increase_prices"], list)

    trends = trending_insights(df)
    assert "seasonality" in trends and trends["seasonality"]
