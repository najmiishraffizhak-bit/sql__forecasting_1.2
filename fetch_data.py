"""
fetch_data.py
-------------
Queries SQL Server and writes the CSV that index.html reads.

Run this locally (or from a GitHub Action) whenever you want to refresh
the dashboard. Then commit + push the resulting CSV.

    python fetch_data.py

Output: all_trucks_forecasting_sql_1.2.csv  (same name the HTML expects)

Credentials are read from environment variables first, then fall back
to the defaults below. NEVER commit real passwords to GitHub — set them
as env vars or GitHub Secrets.
"""

import os
import urllib
import pandas as pd
from sqlalchemy import create_engine

# ------------------------------------------------------------------
# Credentials — prefer environment variables, fall back to defaults
# ------------------------------------------------------------------
SQL_SERVER   = os.getenv("SQL_SERVER",   "IDCDBHOTEL03")
SQL_DATABASE = os.getenv("SQL_DATABASE", "TMHUK_Cube")
SQL_USERNAME = os.getenv("SQL_USERNAME", "SQL_ReadCube")
SQL_PASSWORD = os.getenv("SQL_PASSWORD", "Zxcvb90@123#!")   # <-- change this!
SQL_DRIVER   = os.getenv("SQL_DRIVER",   "ODBC Driver 17 for SQL Server")

OUTPUT_CSV   = "all_trucks_forecasting_sql_1.2.csv"

SQL_QUERY = """
WITH Revenue AS (
    SELECT
        pr.Placed_At as "Customer Number",
        CASE WHEN fl.Serial_No = pr.Serial_Number THEN 'FLEX' ELSE 'CORE' END AS "Contract Type",
        ls.[Local Site Name] AS [Site Name],
        pr.Serial_Number as "Serial Number",
        CASE WHEN mg.Machine_Group IS NULL THEN 'No Group' ELSE mg.Machine_Group end as "Machine Group",
        pr.Meter as "Meter Reading",
        pr.Inv_Date as "Invoice Date",
        pr.Delivery_Date as "Delivery Date",
        pr.[Description],
        pr.Type,
        CASE
            WHEN pr.Type IN ('AGREEMENT', 'EXTERNAL')
                THEN CAST(pr.Labour_Rev   AS DECIMAL(18,2))
                   + CAST(pr.Parts_Rev    AS DECIMAL(18,2))
                   + CAST(pr.Spec_Repairs AS DECIMAL(18,2))
            ELSE 0
        END AS [Total Revenue],
        CAST(pr.Labour_Cost   AS DECIMAL(18,2))
      + CAST(pr.Parts_Cost    AS DECIMAL(18,2))
      + CAST(pr.Spec_Rep_Cost AS DECIMAL(18,2)) AS [Total Cost]
    FROM dbo.ProfitabilityReport_New_Test_AfterSales pr
    JOIN dbo.view_I_Site_Sainsburys_MachineGroup_V2 mg
        ON mg.Serial_Number = pr.Serial_Number
    LEFT JOIN [dbo].[I_Site_Sainsburys_MachineList-LocalSite] ls
        ON ls.[Customer Number] = pr.Placed_At
    LEFT JOIN dbo.[Flex List] fl
        ON pr.Serial_Number = fl.Serial_No
    WHERE pr.File_Month >= '2023-01-01'
      AND pr.Placed_At IN (
            'GB00063527','GB00027813','GB00087216','GB00003240','GB00003466','GB00016892',
            'GB00003506','GB00003440','GB00071668','GB00003450','GB00068701','GB00087793',
            'GB00083136','GB00003251','GB00087790','GB00003424','GB00033053','GB00058976',
            'GB00030195','GB00058977','GB00003535','GB00003441','GB00023622','GB00003494',
            'GB00011336','GB00058975','GB00095322','GB00003262','GB00089809','GB00093310'
          )
)
SELECT
    [Customer Number],
    [Site Name],
    [Serial Number],
    [Machine Group],
    [Meter Reading],
    [Invoice Date],
    [Delivery Date],
    [Description],
    [Total Revenue],
    [Total Cost],
    [Total Revenue] - [Total Cost] AS [Total Profit],
    CASE
        WHEN [Total Revenue] = 0 THEN 0
        ELSE ([Total Revenue] - [Total Cost]) / [Total Revenue]
    END AS [Margin],
    Type,
    [Contract Type]
FROM Revenue
WHERE [Contract Type] = 'CORE'
ORDER BY [Serial Number] ASC, [Invoice Date] ASC;
"""


def build_engine():
    conn_str = (
        f"DRIVER={{{SQL_DRIVER}}};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={SQL_DATABASE};"
        f"UID={SQL_USERNAME};"
        f"PWD={SQL_PASSWORD};"
        f"TrustServerCertificate=yes;"
        f"Encrypt=yes;"
    )
    quoted = urllib.parse.quote_plus(conn_str)
    return create_engine(f"mssql+pyodbc:///?odbc_connect={quoted}", fast_executemany=True)


def main():
    print(f"Connecting to {SQL_SERVER}/{SQL_DATABASE} …")
    engine = build_engine()
    df = pd.read_sql(SQL_QUERY, engine)
    print(f"Pulled {len(df):,} rows.")

    # Normalise NULLs like the CSV reader used to do
    df = df.replace({"NULL": None})

    # Write the CSV that index.html fetches
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}")


if __name__ == "__main__":
    main()