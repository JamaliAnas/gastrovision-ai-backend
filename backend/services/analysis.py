from typing import Dict, List
import pandas as pd

COLUMN_ALIASES = {
    "Produit": {"produit", "product", "item"},
    "Quantité": {"quantité", "quantite", "quantity", "qty", "qte"},
    "Prix": {"prix", "price", "amount"},
}

OPTIONAL_COLUMN_ALIASES = {
    "Date": {"date", "transaction_date", "jour", "datetime"},
}


def load_sales(file_path):
    df = pd.read_csv(file_path)
    normalized = {col.lower().strip(): col for col in df.columns}
    rename_map = {}

    for target, aliases in COLUMN_ALIASES.items():
        source = next((normalized[name] for name in normalized if name in aliases), None)
        if not source:
            friendly = next(iter(aliases))
            raise ValueError(f"Missing required column '{friendly}' in CSV")
        rename_map[source] = target

    for target, aliases in OPTIONAL_COLUMN_ALIASES.items():
        source = next((normalized[name] for name in normalized if name in aliases), None)
        if source:
            rename_map[source] = target

    df = df.rename(columns=rename_map)
    df["Quantité"] = pd.to_numeric(df["Quantité"], errors="coerce")
    df["Prix"] = pd.to_numeric(df["Prix"], errors="coerce")
    df = df.dropna(subset=["Produit", "Quantité", "Prix"])
    df["Produit"] = df["Produit"].astype(str).str.replace(r"^([=+\-@])", r"'\\1", regex=True)

    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    if df.empty:
        raise ValueError("No valid rows found in uploaded file")

    return df


def compute_kpis(df):
    df = df.copy()
    df["Revenue"] = df["Prix"] * df["Quantité"]
    top_products = (
        df.groupby("Produit")["Quantité"]
        .sum()
        .sort_values(ascending=False)
        .head(5)
        .to_dict()
    )
    revenue_series = df["Revenue"]
    return {
        "top_products": top_products,
        "total_revenue": float(revenue_series.sum()),
        "avg_ticket": float(revenue_series.mean()),
    }


def _product_stats(df) -> pd.DataFrame:
    working = df.copy()
    working["Revenue"] = working["Prix"] * working["Quantité"]
    grouped = working.groupby("Produit").agg(
        quantity=("Quantité", "sum"),
        revenue=("Revenue", "sum"),
    )
    grouped["avg_revenue_per_sale"] = grouped["revenue"] / grouped["quantity"].replace(0, pd.NA)
    grouped = grouped.fillna(0)
    return grouped


def menu_engineering_matrix(df):
    stats = _product_stats(df)
    matrix: Dict[str, List[str]] = {"Stars": [], "Plowhorses": [], "Puzzles": [], "Dogs": []}

    pop_threshold = stats["quantity"].median()
    profit_threshold = stats["avg_revenue_per_sale"].median()

    for product, row in stats.iterrows():
        is_popular = row["quantity"] >= pop_threshold
        is_profitable = row["avg_revenue_per_sale"] >= profit_threshold
        if is_popular and is_profitable:
            matrix["Stars"].append(product)
        elif is_popular:
            matrix["Plowhorses"].append(product)
        elif is_profitable:
            matrix["Puzzles"].append(product)
        else:
            matrix["Dogs"].append(product)
    return matrix


def pricing_opportunities(df):
    stats = _product_stats(df)
    overall_price = (stats["revenue"].sum() / stats["quantity"].sum()) if stats["quantity"].sum() else 0
    pop_threshold = stats["quantity"].median()
    price_per_sale = stats["avg_revenue_per_sale"]

    increase_prices = stats[
        (stats["quantity"] >= pop_threshold) & (price_per_sale <= overall_price * 0.9)
    ].sort_values("quantity", ascending=False)

    reduce_costs = stats[
        (stats["quantity"] < pop_threshold) & (price_per_sale >= overall_price * 1.1)
    ].sort_values("revenue", ascending=False)

    bundle_candidates = stats[
        (stats["quantity"] < pop_threshold) & (price_per_sale < overall_price * 0.9)
    ].sort_values("quantity")

    return {
        "increase_prices": increase_prices.head(3).index.tolist(),
        "reduce_costs": reduce_costs.head(3).index.tolist(),
        "bundle_candidates": bundle_candidates.head(3).index.tolist(),
    }


def trending_insights(df):
    if "Date" not in df.columns:
        return {
            "seasonality": ["Aucune donnée temporelle fournie"],
            "momentum_winners": [],
            "momentum_losers": [],
        }

    dated = df.dropna(subset=["Date"]).copy()
    if dated.empty:
        return {
            "seasonality": ["Aucune donnée temporelle exploitable"],
            "momentum_winners": [],
            "momentum_losers": [],
        }

    dated["Revenue"] = dated["Prix"] * dated["Quantité"]
    dated["Month"] = dated["Date"].dt.to_period("M").dt.to_timestamp()
    dated["MonthNum"] = dated["Date"].dt.month

    monthly_totals = dated.groupby("Month")["Revenue"].sum().sort_index()
    if monthly_totals.empty:
        seasonality = []
    else:
        best_month = monthly_totals.idxmax()
        seasonality = [
            f"Mois fort: {best_month.strftime('%B %Y')} ({monthly_totals.max():.0f} MAD)"
        ]

    monthly_product = (
        dated.groupby(["Month", "Produit"])["Quantité"]
        .sum()
        .unstack(fill_value=0)
        .sort_index()
    )

    if monthly_product.shape[0] >= 2:
        growth = monthly_product.iloc[-1] - monthly_product.iloc[-2]
        momentum_winners = growth.sort_values(ascending=False).head(3)
        momentum_losers = growth.sort_values().head(3)
    else:
        momentum_winners = pd.Series(dtype=float)
        momentum_losers = pd.Series(dtype=float)

    return {
        "seasonality": seasonality,
        "momentum_winners": [
            f"{product} (+{int(change)} unités vs dernier mois)"
            for product, change in momentum_winners.items()
            if change > 0
        ],
        "momentum_losers": [
            f"{product} ({int(change)} unités vs dernier mois)"
            for product, change in momentum_losers.items()
            if change < 0
        ],
    }
