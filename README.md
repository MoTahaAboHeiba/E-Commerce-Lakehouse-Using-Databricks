# E-Commerce Lakehouse — Databricks Medallion Architecture

A production-style Lakehouse built on **Databricks** and **Delta Lake** that ingests raw e-commerce data from two disconnected source systems, transforms it through a three-layer **Medallion Architecture**, and delivers a clean, analytics-ready star schema stored in **Unity Catalog**.

The project demonstrates how a Lakehouse unifies data engineering and analytics workloads on a single platform — the same Delta Tables that are written by PySpark pipelines are directly queryable for reporting without any export or transfer step.

---

## Table of Contents

- [Author](#author)
- [Project Overview](#project-overview)
- [Architecture](#architecture)
- [Data Sources](#data-sources)
- [Data Flow](#data-flow)
- [Medallion Layers](#medallion-layers)
  - [Bronze Layer](#bronze-layer)
  - [Silver Layer](#silver-layer)
  - [Gold Layer](#gold-layer)
- [Orchestration](#orchestration)
- [Data Model](#data-model)
- [Data Quality Issues Resolved](#data-quality-issues-resolved)
- [Tech Stack](#tech-stack)
- [Naming Conventions](#naming-conventions)
- [Project Structure](#project-structure)
- [Analytics and Visualization](#analytics-and-visualization)
- [Implemented Enhancements](#implemented-enhancements)
- [Future Work](#future-work)

---

## Author

**Mohamed Taha Abo Heiba** — Data Engineer

I built this project to apply what I have learned in data engineering — from working with raw, messy data all the way to producing business-ready models. It demonstrates an end-to-end data pipeline covering data ingestion, transformation, and dimensional modeling, following industry best practices including Medallion Architecture, ETL process design, and star schema data modeling.

- GitHub: [github.com/MoTahaAboHeiba](https://github.com/MoTahaAboHeiba)
- LinkedIn: [linkedin.com/in/mohamed-taha-abo-heiba](https://linkedin.com/in/mohamed-taha-abo-heiba)

---

## Project Overview

Raw e-commerce data arrives from two disconnected systems — a CRM and an ERP — across 6 CSV files. The data contains encoding inconsistencies, invalid dates, corrupted price values, non-standardized categorical codes, and duplicate customer records across sources.

This project builds a Lakehouse on Databricks that processes that data through three layers:

- **Bronze** — raw ingestion, zero transformation, full fidelity preservation
- **Silver** — cleaning, conforming, and standardizing using PySpark
- **Gold** — dimensional modeling using Spark SQL, producing a star schema ready for analytics

All layers are stored as **Delta Tables**, which provides ACID transaction guarantees, schema enforcement, and time travel on every table in the Lakehouse. The full pipeline runs end-to-end through a scheduled **Databricks Job** with a four-task dependency graph.

---

## Architecture

```
CRM Sources (3 CSV)        ERP Sources (3 CSV)
        |                          |
        v                          v
   [ Bronze Layer ]  <--  Raw ingestion, no transformation
        |
        v
   [ Silver Layer ]  <--  PySpark: cleaning, conforming, standardizing
        |
        v
   [ Gold Layer ]    <--  Spark SQL: star schema, business-ready models
        |
        v
   Delta Tables in Unity Catalog
```

The Lakehouse pattern means there is no separation between the storage layer and the compute layer. PySpark writes Delta Tables, and those same tables are immediately available for SQL analytics — no data movement, no separate warehouse load.

![Data Integration](./Docs/Data_Integration.jpg)

---

## Data Sources

| Source | File | Description |
|--------|------|-------------|
| CRM | `cust_info.csv` | Customer master data |
| CRM | `prd_info.csv` | Product catalog |
| CRM | `sales_details.csv` | Sales transactions |
| ERP | `CUST_AZ12.csv` | Customer demographics |
| ERP | `LOC_A101.csv` | Customer location data |
| ERP | `PX_CAT_G1V2.csv` | Product category hierarchy |

---

## Data Flow

![Data Lineage](./Docs/Data_Lineage_Diagram.jpg)

---

## Medallion Layers

### Bronze Layer

Reads all 6 CSV files from source and writes them directly into Delta Tables with no transformation applied. Column names and data types are preserved exactly as received. The Bronze layer is the immutable source of truth — if anything goes wrong downstream, this layer is the recovery point.

**Tables:**
- `bronze_layer.crm_cust_info`
- `bronze_layer.crm_prd_info`
- `bronze_layer.crm_sales_details`
- `bronze_layer.erp_cust_az12`
- `bronze_layer.erp_loc_a101`
- `bronze_layer.erp_px_cat_g1v2`

---

### Silver Layer

Reads from Bronze Delta Tables and applies data quality rules, cleaning, and standardization using PySpark. All columns are renamed to consistent, business-readable names. Each source system gets its own notebook with transformations specific to the quality issues in that source.

Every Silver notebook adds the `dwh_load_date` audit column (`current_timestamp()`) and loads incrementally with a Delta `MERGE INTO` on the table's business key. The first run falls back to an initial `overwrite` when the target table does not exist yet.

**Tables:**
- `silver_layer.customer_info`
- `silver_layer.product_info`
- `silver_layer.Sales_Details`
- `silver_layer.erp_customer_info`
- `silver_layer.Customer_location`
- `silver_layer.erp_categories_details`

---

### Gold Layer

Reads from Silver Delta Tables and builds dimensional models using Spark SQL. CRM and ERP sources are integrated at this layer — customer data from three separate Silver tables is joined and conformed into a single `Dim_customers`. The output is a clean star schema optimized for analytical queries. Gold models also carry `dwh_load_date` and are upserted with a Delta `MERGE INTO` on their business keys.

**Tables:**
- `gold_layer.Dim_customers`
- `gold_layer.Dim_products`
- `gold_layer.gold_sales`

**Reporting views** (built on the Gold star schema):
- `gold_layer.vw_monthly_sales_trend`
- `gold_layer.vw_revenue_by_country`
- `gold_layer.vw_category_product_performance`

---

## Orchestration

The pipeline is orchestrated using **Databricks Jobs** with a four-task dependency graph enforcing layer execution order:

```
Bronze_Layer  ──►  Silver_Layer  ──►  Validation  ──►  Gold_Layer
```

Each task runs on a **Serverless** cluster. Dependencies are enforced at the Job level — Bronze must succeed before Silver starts, Silver must succeed before Gold starts. A failure at any task stops the pipeline immediately.

The `silver_to_gold_validation` task runs before the Gold notebooks. It checks that every Silver table has rows and that `customer_id`, `product_number` and `order_number` stay under their null-ratio thresholds; any breach raises an exception and stops the pipeline before bad data reaches the star schema. The Gold task also builds the reporting views.

The orchestration notebooks include:
- Timestamped logging per notebook execution
- Execution duration tracking
- Hard failure propagation — exceptions are re-raised, not swallowed
- 30-minute timeout per individual notebook

![ETL Pipeline DAG](./Docs/ETL_Pipeline_DAG.jpeg)

---

## Data Model

Star schema with two dimension tables and one fact table:

```
Dim_Product ──────────────────── Fact_Sales ──────────────────── Dim_Customer
  Product_Key (PK)                 Order_Number                    Customer_Key (PK)
  Product_Id                       Product_Key (FK)                Customer_Id
  Product_Number                   Customer_Key (FK)               Customer_Number
  Product_Name                     Order_Date                      First_Name
  Category_Id                      Ship_Date                       Last_Name
  Category                         Due_Date                        Country
  SubCategory                      Price                           Marital_Status
  Maintenance                      Quantity                        Gender
  Cost                             Sales_Amount                    Birth_Date
  Product_Line                                                      Create_Date
  Start_Date

                              Sales_Amount = Price * Quantity
```

![Data Model](./Docs/Data_model.jpg)

Diagrams were designed using draw.io.

---

## Data Quality Issues Resolved

### CRM — Customer Info
- Removed records with null `customer_id`
- Deduplicated records by `customer_id`, keeping the most complete row
- Trimmed whitespace from all string columns
- Decoded gender codes: `M` to `Male`, `F` to `Female`, anything else to `Unknown`
- Decoded marital status codes: `S` to `Single`, `M` to `Married`, anything else to `Unknown`

### CRM — Product Info
- Replaced null product costs with `0`
- Fixed date format inconsistency — parsed `M/d/yyyy` string to proper `DateType`
- Decoded product line codes: `M` to `Mountain`, `R` to `Road`, `S` to `Other Sales`, `T` to `Touring`
- Extracted `category_id` embedded inside the `product_number` field and cleaned the remainder

### CRM — Sales Details
- Dates were stored as 8-digit integers in `yyyyMMdd` format — cast to string then parsed to `DateType`
- Zero values and malformed dates set to null
- Null and negative prices recalculated as `sales_amount / quantity` where quantity was non-zero

### ERP — Customer Demographics
- Stripped `NAS` prefix from customer ID values
- Removed records where `birthdate` is a future date
- Normalized gender: `M` to `Male`, `F` to `Female`, null or empty to `Unknown`

### ERP — Customer Location
- Removed dashes from customer number to match CRM format for joining
- Normalized country codes: `US` and `USA` to `United States`, `DE` to `Germany`, empty to `Unknown`

### ERP — Product Categories
- Converted `maintenance` flag from `YES`/`NO` string to proper Boolean

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Paradigm | Lakehouse Architecture |
| Platform | Databricks Community Edition |
| Storage Format | Delta Lake (Parquet + Transaction Log) |
| Catalog | Unity Catalog |
| Bronze and Silver | PySpark |
| Gold | Spark SQL |
| Validation | PySpark (row-count and null-threshold gate) |
| BI / Serving | Power BI, Databricks SQL |
| Orchestration | Databricks Jobs (4-task DAG) |
| Compute | Serverless Cluster |
| Diagrams | draw.io |
| Version Control | Git / GitHub |

---

## Naming Conventions

| Layer | Pattern | Example |
|-------|---------|---------|
| Bronze | `<source>_<entity>` | `crm_cust_info` |
| Silver | `<source>_<entity>` | `crm_customer_info` |
| Gold Dimensions | `dim_<entity>` | `dim_customers` |
| Gold Facts | `fact_<entity>` | `fact_sales` |
| Surrogate Keys | `<table>_key` | `customer_key` |
| Technical Columns | `dwh_<column_name>` | `dwh_load_date` |

Full details in [Naming_Conventions.md](./Docs/Naming_Conventions.md)

---

## Project Structure

```
E-Commerce-Databricks-Project/
    Scripts/
        Bronze Layer/
            Bronze
        Silver Layer/
            Silver_CRM_Customer_info
            Silver_CRM_Product_info
            Silver_CRM_Sales_Details
            Silver_ERP_Category
            Silver_ERP_customer
            Silver_ERP_location
        Gold Layer/
            Gold_Dim_customers
            Gold_Dim_products
            Gold_Fact_Sales
            Gold_Analytical_Views
        Orchestration/
            notebook_runner
            silver_orchestration
            gold_orchestration
            silver_to_gold_validation
        BI/
            powerbi_databricks_queries.pq
    tests/
        test_notebooks.py
        test_bi_assets.py
    Docs/
        Data_model.jpg
        Data_Lineage_Diagram.jpg
        Data_Integration.jpg
        ETL_Pipeline_DAG.jpeg
        Naming_Conventions.md
        PowerBI_Setup.md
        ecommerce_dashboard.lvdash.json
        dashboard_chart_data_verified.jpg
```

---

## Analytics and Visualization

The Gold tables and reporting views are stored in Unity Catalog and can be consumed directly by Databricks SQL, the Databricks AI/BI dashboard or Power BI.

### Databricks AI/BI Dashboard
1. Open **Dashboards** in the workspace and select **E-Commerce Lakehouse Dashboard**.
2. The dashboard is built on the three Gold views:

| Widget | Dataset | Gold view |
|---|---|---|
| Monthly Revenue (line) | `monthly_sales_trend` | `vw_monthly_sales_trend` |
| Monthly Orders (bar) | `monthly_sales_trend` | `vw_monthly_sales_trend` |
| Revenue by Country (bar) | `revenue_by_country` | `vw_revenue_by_country` |
| Revenue by Category (bar) | `category_product_performance` | `vw_category_product_performance` |
| Top Categories and Products (table) | `category_product_performance` | `vw_category_product_performance` |

3. The dashboard definition is committed as [`Docs/ecommerce_dashboard.lvdash.json`](./Docs/ecommerce_dashboard.lvdash.json). Re-create the dashboard from it with **Dashboards -> Create -> Import dashboard**, then publish it against a SQL warehouse that can read the catalog.
4. [`Docs/dashboard_chart_data_verified.jpg`](./Docs/dashboard_chart_data_verified.jpg) shows the published dashboard: hovering the line chart opens a tooltip with the revenue for that month (and applies a cross-filter), and the table lists the top products from the Gold view.

### Databricks SQL
1. Open **SQL Editor** in the workspace.
2. Query the catalog directly, for example:
   ```sql
   SELECT * FROM `e-commerce-databricks-project`.gold_layer.vw_monthly_sales_trend;
   ```
3. Build additional dashboards on the Gold tables or views and schedule refreshes.

### Power BI
1. In Power BI Desktop choose **Get Data -> Databricks**.
2. Enter the workspace **Server Hostname** and the **HTTP Path** of the SQL warehouse (found under *SQL Warehouses -> Connection details*).
3. Authenticate with a **Personal Access Token** or OAuth. Never commit the token.
4. Select the `e-commerce-databricks-project` catalog and load `gold_layer.Dim_customers`, `gold_layer.Dim_products`, `gold_layer.gold_sales` and the `vw_*` reporting views.
5. Or paste the ready-made Power Query queries from [`Scripts/BI/powerbi_databricks_queries.pq`](./Scripts/BI/powerbi_databricks_queries.pq) into **Transform Data -> Advanced Editor**.
6. Model the relationships on `customer_key` and `product_key`, add the DAX measures from [`Docs/PowerBI_Setup.md`](./Docs/PowerBI_Setup.md), then publish the report.

---

## Implemented Enhancements

- **Incremental loading** — Bronze, Silver and Gold now use Delta `MERGE INTO` on each table's business key, with an initial-load fallback for empty targets.
- **Auditability** — `dwh_load_date` is added to every Silver and Gold table.
- **Validation gate** — `silver_to_gold_validation` checks row counts and null thresholds before Gold runs and fails the job on breach.
- **Reporting views** — monthly sales trend, revenue by country and category/product performance views on the Gold star schema.
- **AI/BI dashboard** — a published Databricks dashboard with five data widgets over the three Gold reporting views; its definition ships in `Docs/ecommerce_dashboard.lvdash.json`.
- **Power BI assets** — Databricks Power Query queries for the three views plus connection steps and DAX measures, so the report can be rebuilt without embedding credentials.
- **Tests** — `tests/test_notebooks.py` validates notebook JSON, audit columns, MERGE logic and the validation checks; `tests/test_bi_assets.py` validates the dashboard definition and the BI files.

---

## Future Work

- Add slowly changing dimension (SCD Type 2) handling for product and customer attributes
- Parameterize the pipeline for multiple environments (dev / staging / prod)
- Add automated data-quality dashboards and alerting
