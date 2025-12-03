from fastapi import FastAPI, UploadFile, File, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import Base, SalesData
from app.db import SessionLocal, engine
from app.s3_client import s3, MINIO_BUCKET
import pandas as pd
import numpy as np
from io import BytesIO
from typing import Optional, List
from datetime import datetime, date
from collections import Counter

app = FastAPI(title="SaaS Dashboard Backend")

# Crée les tables si elles n'existent pas
Base.metadata.create_all(bind=engine)


# ---------- DB DEPENDENCY ----------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------- HEALTHCHECK ----------
@app.get("/")
def root():
    return {"status": "ok", "message": "backend running"}


# ---------- HELPER : construire la requête de base avec filtres ----------
def build_filtered_query(
    db: Session,
    region: Optional[str],
    product: Optional[str],
    date_from: Optional[date],
    date_to: Optional[date],
):
    query = db.query(SalesData)

    if region:
        query = query.filter(
            func.trim(func.lower(SalesData.region)) == region.strip().lower()
        )
    if product:
        query = query.filter(
            func.trim(func.lower(SalesData.product)) == product.strip().lower()
        )
    if date_from:
        query = query.filter(SalesData.date >= date_from)
    if date_to:
        query = query.filter(SalesData.date <= date_to)

    return query


# ---------- UPLOAD CSV (ROBUSTE) ----------
@app.post("/upload-csv/")
async def upload_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        content = await file.read()
        bytes_io = BytesIO(content)

        # Upload original file to MinIO
        s3.upload_fileobj(BytesIO(content), MINIO_BUCKET, file.filename)

        # Lire le CSV
        df = pd.read_csv(bytes_io, encoding="utf-8")

        # Colonnes attendues
        expected_cols = {"date", "sales", "customers", "region", "product"}
        missing = expected_cols - set(df.columns)
        if missing:
            return {
                "error": f"Colonnes manquantes: {', '.join(missing)}",
                "found": list(df.columns),
            }

        # Supprimer les lignes complètement vides
        df = df.dropna(how="all")

        # Nettoyage des colonnes numériques
        df["sales"] = pd.to_numeric(df["sales"], errors="coerce")
        df["sales"].replace([np.inf, -np.inf], np.nan, inplace=True)
        df["sales"] = df["sales"].fillna(0).astype(int)

        df["customers"] = pd.to_numeric(df["customers"], errors="coerce")
        df["customers"].replace([np.inf, -np.inf], np.nan, inplace=True)
        df["customers"] = df["customers"].fillna(0).astype(int)

        # Nettoyage des dates
        df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
        if df["date"].isna().any():
            return {"error": "Certaines dates sont invalides dans le CSV."}

        # Nettoyage des chaînes
        df["region"] = df["region"].astype(str).str.strip()
        df["product"] = df["product"].astype(str).str.strip()

        inserted = 0
        for _, row in df.iterrows():
            region_val = row["region"]
            product_val = row["product"]

            if region_val in ["", "nan", "None"]:
                region_val = None
            if product_val in ["", "nan", "None"]:
                product_val = None

            record = SalesData(
                date=row["date"],
                sales=int(row["sales"]),
                customers=int(row["customers"]),
                region=region_val,
                product=product_val,
            )
            db.add(record)
            inserted += 1

        db.commit()
        return {"filename": file.filename, "rows_inserted": inserted}

    except Exception as e:
        db.rollback()
        return {"error": str(e)}


# ---------- READ DATA POUR DASHBOARD ----------
@app.get("/sales-data/")
def get_sales_data(
    region: Optional[str] = Query(None),
    product: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    query = build_filtered_query(db, region, product, date_from, date_to)
    rows: List[SalesData] = query.all()

    return [
        {
            "id": r.id,
            "date": r.date.isoformat(),
            "sales": int(r.sales),
            "customers": int(r.customers),
            "region": r.region,
            "product": r.product,
        }
        for r in rows
    ]


# ---------- METRICS SUMMARY ----------
@app.get("/metrics/summary/")
def get_metrics_summary(
    region: Optional[str] = Query(None),
    product: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    query = build_filtered_query(db, region, product, date_from, date_to)
    rows: List[SalesData] = query.all()

    if not rows:
        return {
            "total_sales": 0,
            "total_customers": 0,
            "days_count": 0,
            "avg_sales_per_day": 0,
            "avg_customers_per_day": 0,
            "avg_ticket": 0,
            "top_products": [],
        }

    total_sales = sum(int(r.sales) for r in rows)
    total_customers = sum(int(r.customers) for r in rows)

    dates = sorted({r.date for r in rows if r.date is not None})
    days_count = len(dates)

    avg_sales_per_day = total_sales / days_count if days_count else 0
    avg_customers_per_day = total_customers / days_count if days_count else 0
    avg_ticket = total_sales / total_customers if total_customers else 0

    counter = Counter()
    for r in rows:
        if r.product:
            counter[r.product] += int(r.sales)

    top_products = [
        {"product": name, "total_sales": value}
        for name, value in counter.most_common(3)
    ]

    return {
        "total_sales": total_sales,
        "total_customers": total_customers,
        "days_count": days_count,
        "avg_sales_per_day": avg_sales_per_day,
        "avg_customers_per_day": avg_customers_per_day,
        "avg_ticket": avg_ticket,
        "top_products": top_products,
    }


# ---------- METRICS PAR PRODUIT ----------
@app.get("/metrics/by-product/")
def get_metrics_by_product(
    region: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    query = build_filtered_query(db, region, None, date_from, date_to)
    rows: List[SalesData] = query.all()

    if not rows:
        return []

    stats = {}
    for r in rows:
        key = r.product or "Unknown"
        if key not in stats:
            stats[key] = {"product": key, "total_sales": 0, "total_customers": 0}
        stats[key]["total_sales"] += int(r.sales)
        stats[key]["total_customers"] += int(r.customers)

    return sorted(stats.values(), key=lambda x: x["total_sales"], reverse=True)


# ---------- METRICS PAR RÉGION ----------
@app.get("/metrics/by-region/")
def get_metrics_by_region(
    product: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    query = build_filtered_query(db, None, product, date_from, date_to)
    rows: List[SalesData] = query.all()

    if not rows:
        return []

    stats = {}
    for r in rows:
        key = r.region or "Unknown"
        if key not in stats:
            stats[key] = {"region": key, "total_sales": 0, "total_customers": 0}
        stats[key]["total_sales"] += int(r.sales)
        stats[key]["total_customers"] += int(r.customers)

    return sorted(stats.values(), key=lambda x: x["total_sales"], reverse=True)


# ---------- METRICS PAR SEMAINE ----------
@app.get("/metrics/by-week/")
def get_metrics_by_week(
    region: Optional[str] = Query(None),
    product: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    query = build_filtered_query(db, region, product, date_from, date_to)
    rows: List[SalesData] = query.all()

    if not rows:
        return []

    weekly = {}
    for r in rows:
        if r.date is None:
            continue
        iso_year, iso_week, _ = r.date.isocalendar()
        key = (iso_year, iso_week)
        if key not in weekly:
            weekly[key] = {
                "year": iso_year,
                "week": iso_week,
                "total_sales": 0,
                "total_customers": 0,
            }
        weekly[key]["total_sales"] += int(r.sales)
        weekly[key]["total_customers"] += int(r.customers)

    result = sorted(weekly.values(), key=lambda x: (x["year"], x["week"]))
    return result
