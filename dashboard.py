import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path


# ============================
# CONFIG GLOBALE
# ============================
st.set_page_config(
    page_title="PME Sales & Profit Dashboard",
    layout="wide",
)

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


# ============================
# FONCTIONS UTILITAIRES
# ============================

def prepare_df(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise les colonnes date / year / month / quarter."""
    if "date" not in df.columns:
        st.error("La colonne 'date' est requise dans le dataset.")
        st.stop()

    df["date"] = pd.to_datetime(df["date"])

    if "year" not in df.columns:
        df["year"] = df["date"].dt.year
    if "month" not in df.columns:
        df["month"] = df["date"].dt.month
    if "quarter" not in df.columns:
        df["quarter"] = ((df["month"] - 1) // 3 + 1).astype(int)

    # Colonnes minimales attendues
    expected_cols = [
        "invoice_id", "customer_id", "segment", "region", "channel",
        "product_category", "units", "unit_price",
        "discount_rate", "revenue", "cost", "gross_margin", "returned"
    ]
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        st.warning(f"Colonnes manquantes (dashboard partiel) : {missing}")

    return df


@st.cache_data
def load_demo_data() -> pd.DataFrame:
    """Charge le dataset de démo intégré."""
    demo_path = Path("sme_sales_demo.csv")
    if not demo_path.exists():
        st.error("Fichier de démo introuvable : 'sme_sales_demo.csv' dans le même dossier que dashboard.py")
        st.stop()

    df = pd.read_csv(demo_path)
    return prepare_df(df)


@st.cache_data
def load_data(uploaded_file=None, default_path: str | None = None) -> pd.DataFrame:
    """Charge un CSV (upload ou chemin local) et le prépare."""
    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
    elif default_path is not None:
        df = pd.read_csv(default_path)
    else:
        st.error("Aucun fichier de données fourni.")
        st.stop()
    return prepare_df(df)


def kpi_card(label, value, delta=None, format_str="{:,.0f}", help_text=None):
    col = st.container()
    with col:
        if delta is not None:
            st.metric(label, format_str.format(value), delta)
        else:
            st.metric(label, format_str.format(value))
        if help_text:
            st.caption(help_text)


# ============================
# SIDEBAR : CHOIX DES DONNÉES
# ============================

st.sidebar.title("⚙️ Paramètres de données")

data_mode = st.sidebar.radio(
    "Source des données",
    ["Démo", "PME sauvegardée", "Fichier CSV"],
)

# Liste des datasets PME existants
saved_files = sorted(DATA_DIR.glob("*.csv"))
saved_names = [f.stem for f in saved_files]

selected_company = None
if data_mode == "PME sauvegardée":
    if saved_names:
        selected_company = st.sidebar.selectbox(
            "Choisir une PME",
            saved_names,
        )
    else:
        st.sidebar.info("Aucune PME sauvegardée pour l'instant. Utilisation du mode Démo.")
        data_mode = "Démo"

uploaded_file = None
company_name_to_save = None

if data_mode == "Fichier CSV":
    uploaded_file = st.sidebar.file_uploader(
        "Fichier CSV des ventes PME",
        type=["csv"],
    )
    company_name_to_save = st.sidebar.text_input(
        "Nom de la PME (pour la sauvegarder)",
        placeholder="Ex: Boucherie_Trois-Rivieres",
    )
    save_btn = st.sidebar.button("Enregistrer ce dataset pour cette PME")

    if save_btn:
        if uploaded_file is None:
            st.sidebar.error("Tu dois d'abord choisir un fichier.")
        elif not company_name_to_save.strip():
            st.sidebar.error("Tu dois entrer un nom de PME.")
        else:
            target_path = DATA_DIR / f"{company_name_to_save.strip()}.csv"
            content = uploaded_file.getvalue()
            target_path.write_bytes(content)
            st.sidebar.success(f"Dataset enregistré sous {target_path.name}. Recharge la page pour le voir dans 'PME sauvegardée'.")


# ============================
# CHARGEMENT DU DATAFRAME
# ============================

if data_mode == "Démo":
    df = load_demo_data()

elif data_mode == "PME sauvegardée" and selected_company is not None:
    file_path = DATA_DIR / f"{selected_company}.csv"
    if not file_path.exists():
        st.error(f"Fichier introuvable : {file_path}")
        st.stop()
    df_raw = pd.read_csv(file_path)
    df = prepare_df(df_raw)

elif data_mode == "Fichier CSV":
    if uploaded_file is None:
        st.warning("Charge un fichier CSV pour continuer.")
        st.stop()
    df = load_data(uploaded_file, default_path=None)
else:
    st.error("Impossible de charger les données.")
    st.stop()


# ============================
# FILTRES GLOBAUX
# ============================

st.sidebar.markdown("---")
st.sidebar.title("🎯 Filtres d'analyse")

years = sorted(df["year"].unique())
segments = sorted(df["segment"].dropna().unique()) if "segment" in df.columns else []
regions = sorted(df["region"].dropna().unique()) if "region" in df.columns else []
channels = sorted(df["channel"].dropna().unique()) if "channel" in df.columns else []
categories = sorted(df["product_category"].dropna().unique()) if "product_category" in df.columns else []

selected_years = st.sidebar.multiselect("Année", years, default=years[-1:])
selected_segments = st.sidebar.multiselect("Segment", segments, default=segments if segments else [])
selected_regions = st.sidebar.multiselect("Région", regions, default=regions if regions else [])
selected_channels = st.sidebar.multiselect("Canal", channels, default=channels if channels else [])
selected_categories = st.sidebar.multiselect("Catégorie produit", categories, default=categories if categories else [])

st.sidebar.caption("Tous les onglets respectent ces filtres.")

# Filtrage
fdf = df.copy()
if selected_years:
    fdf = fdf[fdf["year"].isin(selected_years)]
if segments and selected_segments:
    fdf = fdf[fdf["segment"].isin(selected_segments)]
if regions and selected_regions:
    fdf = fdf[fdf["region"].isin(selected_regions)]
if channels and selected_channels:
    fdf = fdf[fdf["channel"].isin(selected_channels)]
if categories and selected_categories:
    fdf = fdf[fdf["product_category"].isin(selected_categories)]

if fdf.empty:
    st.warning("Aucune donnée pour ces filtres.")
    st.stop()


# ============================
# ONGLES / TABS
# ============================

tabs = st.tabs(
    [
        "📊 Executive Overview",
        "📈 Sales Analytics",
        "🧑‍💼 Customers & Segments",
        "⚙️ Profit & Operations",
        "🔍 Data Explorer",
    ]
)


# ============================
# 1. EXECUTIVE OVERVIEW
# ============================

with tabs[0]:
    st.title("📊 Executive Overview")

    # KPIs
    total_rev = float(fdf["revenue"].sum())
    total_margin = float(fdf["gross_margin"].sum()) if "gross_margin" in fdf.columns else 0.0
    margin_pct = total_margin / total_rev if total_rev != 0 else 0
    invoice_count = fdf["invoice_id"].nunique() if "invoice_id" in fdf.columns else 0
    aov = float(total_rev / invoice_count) if invoice_count else 0
    return_rate = float(fdf["returned"].mean()) if "returned" in fdf.columns else 0
    cust_count = fdf["customer_id"].nunique() if "customer_id" in fdf.columns else 0
    rev_per_customer = float(total_rev / cust_count) if cust_count else 0

    # YoY
    yoy_delta = None
    if len(selected_years) == 1:
        year = selected_years[0]
        prev_year = year - 1
        rev_curr = df[df["year"] == year]["revenue"].sum()
        rev_prev = df[df["year"] == prev_year]["revenue"].sum() if prev_year in years else None
        if rev_prev and rev_prev != 0:
            yoy_delta = f"{(rev_curr - rev_prev) / rev_prev * 100:,.1f}%"
        elif rev_prev == 0:
            yoy_delta = "N/A"

    kpi_cols = st.columns(5)
    with kpi_cols[0]:
        kpi_card("Revenu total", total_rev, delta=yoy_delta, format_str="{:,.0f} $")
    with kpi_cols[1]:
        kpi_card("Marge brute", total_margin, format_str="{:,.0f} $")
    with kpi_cols[2]:
        kpi_card("Marge brute %", margin_pct * 100, format_str="{:,.1f} %")
    with kpi_cols[3]:
        kpi_card("Panier moyen", aov, format_str="{:,.0f} $")
    with kpi_cols[4]:
        kpi_card("Taux de retour", return_rate * 100, format_str="{:,.2f} %")

    st.markdown("---")

    # Revenus mensuels
    st.subheader("Revenus mensuels & saisonnalité")

    monthly = (
        fdf.groupby(["year", "month"], as_index=False)
        .agg(revenue=("revenue", "sum"))
    )
    monthly["month_label"] = monthly["month"].astype(str).str.zfill(2)

    fig_month = px.line(
        monthly,
        x="month_label",
        y="revenue",
        color="year",
        markers=True,
        labels={"month_label": "Mois", "revenue": "Revenu"},
        title="Revenu mensuel par année",
    )
    fig_month.update_layout(legend_title_text="Année")
    st.plotly_chart(fig_month, use_container_width=True)

    # Contribution par catégorie
    st.subheader("Contribution par catégorie de produits")

    if "product_category" in fdf.columns:
        cat = (
            fdf.groupby("product_category", as_index=False)
            .agg(
                revenue=("revenue", "sum"),
                gross_margin=("gross_margin", "sum") if "gross_margin" in fdf.columns else ("revenue", "sum"),
            )
        )
        if "gross_margin" in fdf.columns:
            cat["margin_pct"] = cat["gross_margin"] / cat["revenue"]
        else:
            cat["margin_pct"] = 0

        col1, col2 = st.columns(2)
        with col1:
            fig_cat_rev = px.bar(
                cat,
                x="product_category",
                y="revenue",
                title="Revenu par catégorie",
                labels={"product_category": "Catégorie", "revenue": "Revenu"},
            )
            st.plotly_chart(fig_cat_rev, use_container_width=True)
        with col2:
            fig_cat_margin = px.bar(
                cat,
                x="product_category",
                y="margin_pct",
                title="Marge brute % par catégorie",
                labels={"product_category": "Catégorie", "margin_pct": "Marge %"},
            )
            st.plotly_chart(fig_cat_margin, use_container_width=True)

    st.subheader("Performance par région")

    if "region" in fdf.columns:
        reg = (
            fdf.groupby("region", as_index=False)
            .agg(
                revenue=("revenue", "sum"),
                gross_margin=("gross_margin", "sum") if "gross_margin" in fdf.columns else ("revenue", "sum"),
            )
        )
        if "gross_margin" in fdf.columns:
            reg["margin_pct"] = reg["gross_margin"] / reg["revenue"]
        else:
            reg["margin_pct"] = 0

        fig_reg = px.bar(
            reg,
            x="region",
            y="revenue",
            color="margin_pct",
            labels={"region": "Région", "revenue": "Revenu", "margin_pct": "Marge %"},
            title="Revenu & marge par région",
        )
        st.plotly_chart(fig_reg, use_container_width=True)


# ============================
# 2. SALES ANALYTICS
# ============================

with tabs[1]:
    st.title("📈 Sales Analytics")

    st.subheader("Revenus dans le temps")

    time_grain = st.selectbox("Granularité temporelle", ["Jour", "Mois", "Trimestre"])

    if time_grain == "Jour":
        time_df = (
            fdf.groupby("date", as_index=False)
            .agg(revenue=("revenue", "sum"))
        )
        x_col = "date"
    elif time_grain == "Mois":
        time_df = (
            fdf.groupby(["year", "month"], as_index=False)
            .agg(revenue=("revenue", "sum"))
        )
        time_df["period"] = pd.to_datetime(
            time_df["year"].astype(str) + "-" + time_df["month"].astype(str) + "-01"
        )
        x_col = "period"
    else:  # Trimestre
        time_df = (
            fdf.groupby(["year", "quarter"], as_index=False)
            .agg(revenue=("revenue", "sum"))
        )
        time_df["period"] = time_df["year"].astype(str) + "-T" + time_df["quarter"].astype(str)
        x_col = "period"

    fig_time = px.line(
        time_df,
        x=x_col,
        y="revenue",
        labels={"revenue": "Revenu"},
        markers=True,
        title=f"Revenus par {time_grain.lower()}",
    )
    st.plotly_chart(fig_time, use_container_width=True)

    st.subheader("Mix produits & canaux")

    col1, col2 = st.columns(2)
    if "product_category" in fdf.columns:
        with col1:
            prod_mix = (
                fdf.groupby("product_category", as_index=False)
                .agg(revenue=("revenue", "sum"))
            )
            fig_prod = px.pie(prod_mix, names="product_category", values="revenue", title="Mix revenus par catégorie")
            st.plotly_chart(fig_prod, use_container_width=True)
    if "channel" in fdf.columns:
        with col2:
            channel_mix = (
                fdf.groupby("channel", as_index=False)
                .agg(revenue=("revenue", "sum"))
            )
            fig_chan = px.bar(channel_mix, x="channel", y="revenue", title="Revenu par canal")
            st.plotly_chart(fig_chan, use_container_width=True)

    st.subheader("Impact des rabais")

    if "discount_rate" in fdf.columns:
        disc = (
            fdf.groupby("discount_rate", as_index=False)
            .agg(
                revenue=("revenue", "sum"),
                gross_margin=("gross_margin", "sum") if "gross_margin" in fdf.columns else ("revenue", "sum"),
            )
        )
        if "gross_margin" in fdf.columns:
            disc["margin_pct"] = disc["gross_margin"] / disc["revenue"]
        else:
            disc["margin_pct"] = 0
        fig_disc = px.bar(
            disc,
            x="discount_rate",
            y="revenue",
            color="margin_pct",
            labels={"discount_rate": "Taux de rabais", "revenue": "Revenu", "margin_pct": "Marge %"},
            title="Revenu & marge selon le rabais",
        )
        st.plotly_chart(fig_disc, use_container_width=True)


# ============================
# 3. CUSTOMERS & SEGMENTS
# ============================

with tabs[2]:
    st.title("🧑‍💼 Customers & Segments")

    if "customer_id" in fdf.columns:
        st.subheader("Top clients par revenu")

        top_n = st.slider("Nombre de clients à afficher", 5, 50, 10)

        cust = (
            fdf.groupby("customer_id", as_index=False)
            .agg(
                revenue=("revenue", "sum"),
                gross_margin=("gross_margin", "sum") if "gross_margin" in fdf.columns else ("revenue", "sum"),
                n_invoices=("invoice_id", "nunique") if "invoice_id" in fdf.columns else ("revenue", "count"),
            )
        )
        cust["avg_ticket"] = cust["revenue"] / cust["n_invoices"]
        top_cust = cust.sort_values("revenue", ascending=False).head(top_n)

        fig_top_cust = px.bar(
            top_cust,
            x="customer_id",
            y="revenue",
            title=f"Top {top_n} clients (par revenu)",
        )
        st.plotly_chart(fig_top_cust, use_container_width=True)

        st.subheader("Table clients (détail)")
        st.dataframe(
            cust.sort_values("revenue", ascending=False),
            use_container_width=True,
            height=400,
        )

    st.subheader("Analyse par segment")

    if "segment" in fdf.columns and "customer_id" in fdf.columns:
        seg = (
            fdf.groupby("segment", as_index=False)
            .agg(
                revenue=("revenue", "sum"),
                gross_margin=("gross_margin", "sum") if "gross_margin" in fdf.columns else ("revenue", "sum"),
                n_customers=("customer_id", "nunique"),
            )
        )
        seg["rev_per_customer"] = seg["revenue"] / seg["n_customers"]
        if "gross_margin" in fdf.columns:
            seg["margin_pct"] = seg["gross_margin"] / seg["revenue"]
        else:
            seg["margin_pct"] = 0

        col1, col2 = st.columns(2)
        with col1:
            fig_seg_rev = px.bar(
                seg,
                x="segment",
                y="revenue",
                title="Revenu par segment",
            )
            st.plotly_chart(fig_seg_rev, use_container_width=True)
        with col2:
            fig_seg_rpc = px.bar(
                seg,
                x="segment",
                y="rev_per_customer",
                title="Revenu par client (par segment)",
            )
            st.plotly_chart(fig_seg_rpc, use_container_width=True)


# ============================
# 4. PROFIT & OPERATIONS
# ============================

with tabs[3]:
    st.title("⚙️ Profit & Operations")

    st.subheader("Coût vs revenu par catégorie")

    if "product_category" in fdf.columns and "cost" in fdf.columns and "gross_margin" in fdf.columns:
        cat_op = (
            fdf.groupby("product_category", as_index=False)
            .agg(
                revenue=("revenue", "sum"),
                cost=("cost", "sum"),
                gross_margin=("gross_margin", "sum"),
            )
        )
        cat_op["margin_pct"] = cat_op["gross_margin"] / cat_op["revenue"]

        fig_cost = px.bar(
            cat_op.melt(
                id_vars=["product_category"],
                value_vars=["revenue", "cost", "gross_margin"],
                var_name="type",
                value_name="amount",
            ),
            x="product_category",
            y="amount",
            color="type",
            title="Revenu, coût et marge par catégorie",
        )
        st.plotly_chart(fig_cost, use_container_width=True)

    st.subheader("Taux de retour par catégorie / région")

    if "returned" in fdf.columns:
        if "product_category" in fdf.columns:
            ret_cat = (
                fdf.groupby("product_category", as_index=False)
                .agg(
                    return_rate=("returned", "mean"),
                    revenue=("revenue", "sum"),
                )
            )
            fig_ret_cat = px.scatter(
                ret_cat,
                x="return_rate",
                y="revenue",
                size="revenue",
                hover_name="product_category",
                title="Taux de retour vs revenu (par catégorie)",
                labels={"return_rate": "Taux de retour"},
            )
            st.plotly_chart(fig_ret_cat, use_container_width=True)

        if "region" in fdf.columns:
            ret_reg = (
                fdf.groupby("region", as_index=False)
                .agg(
                    return_rate=("returned", "mean"),
                    revenue=("revenue", "sum"),
                )
            )
            fig_ret_reg = px.bar(
                ret_reg,
                x="region",
                y="return_rate",
                title="Taux de retour par région",
                labels={"return_rate": "Taux de retour"},
            )
            st.plotly_chart(fig_ret_reg, use_container_width=True)

    st.subheader("Transactions à forte / faible marge")

    if "gross_margin" in fdf.columns and "revenue" in fdf.columns:
        fdf = fdf.copy()
        fdf["margin_pct_row"] = fdf["gross_margin"] / fdf["revenue"].replace(0, pd.NA)
        low_margin = fdf.nsmallest(10, "margin_pct_row")
        high_margin = fdf.nlargest(10, "margin_pct_row")

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**10 ventes les moins margées**")
            st.dataframe(
                low_margin[["date", "invoice_id", "customer_id", "product_category", "revenue", "gross_margin", "margin_pct_row"]],
                use_container_width=True,
            )
        with col2:
            st.markdown("**10 ventes les plus margées**")
            st.dataframe(
                high_margin[["date", "invoice_id", "customer_id", "product_category", "revenue", "gross_margin", "margin_pct_row"]],
                use_container_width=True,
            )


# ============================
# 5. DATA EXPLORER
# ============================

with tabs[4]:
    st.title("🔍 Data Explorer")

    st.write("Vue brute filtrable des transactions (après filtres globaux).")

    st.dataframe(
        fdf.sort_values("date", ascending=False),
        use_container_width=True,
        height=600,
    )

    st.download_button(
        "📥 Télécharger les données filtrées (CSV)",
        fdf.to_csv(index=False).encode("utf-8"),
        "filtered_data.csv",
        "text/csv",
    )
