import argparse
import numpy as np
import pandas as pd
from datetime import date


# -----------------------------
# CONFIG GLOBALE
# -----------------------------

# Saison : facteur par mois (1.0 = normal)
MONTHLY_FACTOR = {
    1: 0.9,  2: 0.9,  3: 1.0,  4: 1.05,
    5: 1.1,  6: 1.15, 7: 1.2,  8: 1.1,
    9: 1.0, 10: 1.1, 11: 1.4, 12: 1.6
}

# Croissance annuelle (1.0 = année de base)
YEAR_FACTOR = {
    # Tu peux ajuster ça facilement
    # année: multiplicateur de volume
}

# Catégories produits
PRODUCT_CATEGORIES = ["Abonnement", "Service", "Matériel", "Logiciel"]

# Plages de prix par catégorie (min, max)
PRODUCT_PRICE_RANGES = {
    "Abonnement": (50, 200),
    "Service":    (200, 1500),
    "Matériel":   (100, 2500),
    "Logiciel":   (80, 1200),
}

# Marges typiques par catégorie (min, max)
PRODUCT_COST_MARGIN = {
    "Abonnement": (0.30, 0.50),
    "Service":    (0.40, 0.60),
    "Matériel":   (0.50, 0.75),
    "Logiciel":   (0.25, 0.45),
}

# Divers
REGIONS = ["Québec", "Ontario", "Prairies", "Atlantique", "Ouest"]
CHANNELS = ["En ligne", "Représentant", "Téléphone"]
SEGMENTS = ["Particulier", "PME", "Entreprise"]


def build_year_factor(start_year: int, end_year: int, base_growth: float = 0.10) -> dict:
    """
    Construit un dict YEAR_FACTOR si non défini, avec une croissance annuelle
    approximative (ex: +10% par année).
    """
    factors = {}
    current = 1.0
    for y in range(start_year, end_year + 1):
        factors[y] = current
        current *= (1.0 + base_growth)
    return factors


def generate_sme_sales(
    start_year: int,
    end_year: int,
    base_lambda: float = 10.0,
    weekend_factor: float = 0.7,
    return_rate: float = 0.03,
    seed: int = 42
) -> pd.DataFrame:
    """
    Génère un dataset de ventes pour une PME entre start_year et end_year inclus.
    Chaque ligne = une facture / transaction.
    """
    np.random.seed(seed)

    # Si YEAR_FACTOR global est vide, on le génère automatiquement
    if len(YEAR_FACTOR) == 0:
        year_factor_local = build_year_factor(start_year, end_year, base_growth=0.12)
    else:
        year_factor_local = YEAR_FACTOR

    # Générer toutes les dates
    start_date = date(start_year, 1, 1)
    end_date = date(end_year, 12, 31)
    dates = pd.date_range(start_date, end_date, freq="D")

    rows = []
    invoice_counter = 1

    for d in dates:
        y = d.year
        m = d.month

        # Volume de commandes moyen du jour (Poisson)
        lam = base_lambda
        lam *= MONTHLY_FACTOR.get(m, 1.0)
        lam *= year_factor_local.get(y, 1.0)

        # Effet week-end
        if d.weekday() >= 5:  # 5 = samedi, 6 = dimanche
            lam *= weekend_factor

        # Nombre de commandes ce jour-là
        n_orders = np.random.poisson(lam)
        if n_orders <= 0:
            continue

        for _ in range(n_orders):
            # Catégorie produit
            category = np.random.choice(
                PRODUCT_CATEGORIES,
                p=[0.35, 0.20, 0.25, 0.20]
            )

            # Prix & quantités
            min_price, max_price = PRODUCT_PRICE_RANGES[category]
            unit_price = float(np.round(np.random.uniform(min_price, max_price), 2))

            if category == "Abonnement":
                units = int(np.random.randint(1, 6))   # 1 à 5
            else:
                units = int(np.random.randint(1, 11))  # 1 à 10

            # Rabais
            discount_rate = float(
                np.round(
                    np.random.choice([0.0, 0.05, 0.10, 0.15],
                                     p=[0.55, 0.25, 0.15, 0.05]),
                    2
                )
            )

            gross_price = unit_price * units
            net_revenue = float(np.round(gross_price * (1.0 - discount_rate), 2))

            # Coût et marge
            min_margin, max_margin = PRODUCT_COST_MARGIN[category]
            margin_rate = float(np.random.uniform(min_margin, max_margin))
            cost = float(np.round(net_revenue * (1.0 - margin_rate), 2))
            gross_margin = float(np.round(net_revenue - cost, 2))

            # Métadonnées client / ventes
            customer_id = f"CUST-{np.random.randint(1, 1201):04d}"
            region = np.random.choice(REGIONS, p=[0.4, 0.25, 0.15, 0.1, 0.1])
            channel = np.random.choice(CHANNELS, p=[0.6, 0.25, 0.15])
            segment = np.random.choice(SEGMENTS, p=[0.35, 0.45, 0.2])

            returned = int(
                np.random.choice([0, 1], p=[1.0 - return_rate, return_rate])
            )

            rows.append({
                "invoice_id": f"INV-{invoice_counter:07d}",
                "date": d.date().isoformat(),
                "year": y,
                "month": m,
                "quarter": int((m - 1) // 3 + 1),
                "customer_id": customer_id,
                "segment": segment,
                "region": region,
                "channel": channel,
                "product_category": category,
                "units": units,
                "unit_price": unit_price,
                "discount_rate": discount_rate,
                "revenue": net_revenue,
                "cost": cost,
                "gross_margin": gross_margin,
                "returned": returned
            })

            invoice_counter += 1

    df = pd.DataFrame(rows)
    return df


def main():
    parser = argparse.ArgumentParser(
        description="Génère un dataset de ventes réaliste pour une PME."
    )
    parser.add_argument("--start-year", type=int, default=2022,
                        help="Année de début (incluse).")
    parser.add_argument("--end-year", type=int, default=2024,
                        help="Année de fin (incluse).")
    parser.add_argument("--output", type=str, default="sme_sales.csv",
                        help="Chemin du fichier CSV de sortie.")
    parser.add_argument("--seed", type=int, default=42,
                        help="Graine aléatoire (pour reproduire les mêmes données).")
    parser.add_argument("--base-lambda", type=float, default=10.0,
                        help="Volume moyen de commandes quotidiennes (base).")

    args = parser.parse_args()

    df = generate_sme_sales(
        start_year=args.start_year,
        end_year=args.end_year,
        base_lambda=args.base_lambda,
        seed=args.seed
    )

    df.to_csv(args.output, index=False, encoding="utf-8")
    print(f"Dataset généré : {args.output}")
    print(f"Nombre de lignes : {len(df):,}".replace(",", " "))


if __name__ == "__main__":
    main()
