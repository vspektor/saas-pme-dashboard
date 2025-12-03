import pandas as pd
import numpy as np
from datetime import date
from pathlib import Path


# ===============================
# PARAMÈTRES DU DATASET
# ===============================

START_YEAR = 2022
END_YEAR = 2024
OUTPUT_FILE = "sme_sales_demo.csv"

np.random.seed(42)

# Saison : facteur par mois
MONTHLY_FACTOR = {
    1: 0.9,  2: 0.9,  3: 1.0,  4: 1.05,
    5: 1.1,  6: 1.15, 7: 1.2,  8: 1.1,
    9: 1.0, 10: 1.1, 11: 1.4, 12: 1.6
}

# Croissance annuelle
YEAR_FACTOR = {
    2022: 1.00,
    2023: 1.12,
    2024: 1.25,
}

# Catégories
PRODUCT_CATEGORIES = ["Abonnement", "Service", "Matériel", "Logiciel"]

# Prix min-max par catégorie
PRICE_RANGES = {
    "Abonnement": (50, 200),
    "Service":    (200, 1500),
    "Matériel":   (100, 2500),
    "Logiciel":   (80, 1200),
}

# Marges min-max par catégorie
MARGIN_RANGES = {
    "Abonnement": (0.30, 0.50),
    "Service":    (0.40, 0.60),
    "Matériel":   (0.50, 0.75),
    "Logiciel":   (0.25, 0.45),
}

# Autres
REGIONS = ["Québec", "Ontario", "Prairies", "Atlantique", "Ouest"]
CHANNELS = ["En ligne", "Représentant", "Téléphone"]
SEGMENTS = ["Particulier", "PME", "Entreprise"]

BASE_LAMBDA = 10  # volume moyen par jour
WEEKEND_FACTOR = 0.7
RETURN_RATE = 0.03


# ===============================
# GÉNÉRATION DES DONNÉES
# ===============================

def generate_dataset(start_year, end_year):
    dates = pd.date_range(f"{start_year}-01-01", f"{end_year}-12-31", freq="D")
    rows = []
    invoice_id_counter = 1

    for d in dates:
        year = d.year
        month = d.month

        # Volume de commandes
        lam = BASE_LAMBDA
        lam *= MONTHLY_FACTOR.get(month, 1.0)
        lam *= YEAR_FACTOR.get(year, 1.0)

        if d.weekday() >= 5:  # week-end
            lam *= WEEKEND_FACTOR

        n_orders = np.random.poisson(lam)
        if n_orders == 0:
            continue

        for _ in range(n_orders):
            category = np.random.choice(PRODUCT_CATEGORIES, p=[0.35, 0.20, 0.25, 0.20])

            price_min, price_max = PRICE_RANGES[category]
            unit_price = np.round(np.random.uniform(price_min, price_max), 2)

            units = np.random.randint(1, 11) if category != "Abonnement" else np.random.randint(1, 6)
            discount = np.random.choice([0, 0.05, 0.10, 0.15], p=[0.55, 0.25, 0.15, 0.05])

            gross = unit_price * units
            revenue = np.round(gross * (1 - discount), 2)

            margin_min, margin_max = MARGIN_RANGES[category]
            margin_rate = np.random.uniform(margin_min, margin_max)
            cost = np.round(revenue * (1 - margin_rate), 2)

            returned = np.random.choice([0, 1], p=[1 - RETURN_RATE, RETURN_RATE])

            rows.append({
                "invoice_id": f"INV-{invoice_id_counter:07d}",
                "date": d.date().isoformat(),
                "year": year,
                "month": month,
                "quarter": (month - 1) // 3 + 1,
                "customer_id": f"CUST-{np.random.randint(1, 1201):04d}",
                "segment": np.random.choice(SEGMENTS, p=[0.35, 0.45, 0.20]),
                "region": np.random.choice(REGIONS, p=[0.40, 0.25, 0.15, 0.10, 0.10]),
                "channel": np.random.choice(CHANNELS, p=[0.60, 0.25, 0.15]),
                "product_category": category,
                "units": units,
                "unit_price": unit_price,
                "discount_rate": discount,
                "revenue": revenue,
                "cost": cost,
                "gross_margin": revenue - cost,
                "returned": returned,
            })

            invoice_id_counter += 1

    return pd.DataFrame(rows)


# ===============================
# MAIN
# ===============================

if __name__ == "__main__":
    df = generate_dataset(START_YEAR, END_YEAR)
    df.to_csv(OUTPUT_FILE, index=False)
    print(f"Dataset généré : {OUTPUT_FILE}")
    print(f"Lignes générées : {len(df):,}")
