import sqlite3
import pandas as pd

db_path = r"c:\Users\saket\.gemini\antigravity-ide\scratch\cyber-audit-platform\backend\cyber_audit.db"
conn = sqlite3.connect(db_path)

tables = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table'", conn)["name"].tolist()
print("Tables:", tables)

for t in tables:
    df = pd.read_sql(f"SELECT * FROM {t}", conn)
    print(f"\n--- Table: {t} | Shape: {df.shape} ---")
    print("Columns:", df.columns.tolist())
    print("Nulls:", {k: int(v) for k, v in df.isnull().sum().items() if v > 0})
    print("Duplicate rows:", int(df.duplicated().sum()))
    if "discovery_date" in df.columns:
        df["discovery_date"] = pd.to_datetime(df["discovery_date"])
        print("discovery_date min:", df["discovery_date"].min(), "max:", df["discovery_date"].max(), "unique:", df["discovery_date"].nunique())
    if "audit_date" in df.columns:
        df["audit_date"] = pd.to_datetime(df["audit_date"])
        print("audit_date min:", df["audit_date"].min(), "max:", df["audit_date"].max(), "unique:", df["audit_date"].nunique())
    if "severity_label" in df.columns:
        print("severity_label counts:", df["severity_label"].value_counts().to_dict())
