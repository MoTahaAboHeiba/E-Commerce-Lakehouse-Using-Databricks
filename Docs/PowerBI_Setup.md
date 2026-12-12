# Power BI setup for the E-Commerce Lakehouse

The Gold layer is exposed through a Databricks SQL warehouse. Power BI Desktop
is Windows-only, so this repository ships the connection settings, ready-to-use
Power Query (M) queries and DAX measures instead of a generated `.pbix` file.
Build the report in Power BI Desktop by following the steps below, then save
the `.pbix` locally (or publish it to a Power BI workspace); never commit a
file that contains credentials.

## Connection details

| Setting | Value |
|---|---|
| Server hostname | `dbc-859c054d-8189.cloud.databricks.com` |
| HTTP path | `/sql/1.0/warehouses/48c9f5d12f5ab658` |
| Catalog | `e-commerce-databricks-project` |
| Schema | `gold_layer` |
| Authentication | Personal access token or OAuth (never commit the token) |
| Connectivity mode | Import (scheduled refresh) or DirectQuery (live) |

No token or other secret is stored in this repository or in
`Scripts/BI/powerbi_databricks_queries.pq`.

## Build the report

1. Open Power BI Desktop and choose **Get Data > Databricks**.
2. Enter the **Server hostname** and **HTTP path** from the table above.
3. Under **Advanced options** set the default catalog to
   `e-commerce-databricks-project` and the database to `gold_layer`.
4. Authenticate with a personal access token or OAuth. Choose **Import** or
   **DirectQuery**, then **Connect**.
5. In the Navigator select the three views, or open **Transform Data >
   Advanced Editor** and paste the three queries from
   `Scripts/BI/powerbi_databricks_queries.pq` one at a time, naming them
   `vw_monthly_sales_trend`, `vw_revenue_by_country` and
   `vw_category_product_performance`.
6. Add the DAX measures below, then build the report pages:
   - **Monthly revenue and orders** - line chart of `[Total Revenue]` and
     column chart of `[Total Orders]` by `Month`.
   - **Revenue by country** - filled map or bar chart of
     `[Country Revenue]` by `country`.
   - **Top categories and products** - bar chart of `[Product Revenue]` by
     `category`, plus a table of `product_name`, `total_revenue`, `units_sold`
     and `order_count`.

## DAX measures

The views are pre-aggregated at different grains. Keep each measure scoped to
its own table: the monthly view is additive across months, while the country
and product views are additive only within their own dimension. If one visual
must slice revenue by country **and** product, import the `gold_sales` fact
table together with `Dim_customers` and `Dim_products` and relate them on the
business keys.

```dax
-- Monthly trend (vw_monthly_sales_trend)
Total Revenue   = SUM ( vw_monthly_sales_trend[total_sales] )
Total Orders    = SUM ( vw_monthly_sales_trend[order_count] )
Total Quantity  = SUM ( vw_monthly_sales_trend[total_quantity] )
Avg Order Value = DIVIDE ( [Total Revenue], [Total Orders] )

Revenue MoM % =
VAR CurrentRevenue = [Total Revenue]
VAR PriorRevenue =
    CALCULATE (
        [Total Revenue],
        DATEADD ( vw_monthly_sales_trend[sales_month], -1, MONTH )
    )
RETURN
    DIVIDE ( CurrentRevenue - PriorRevenue, PriorRevenue )

Revenue YTD =
TOTALYTD ( [Total Revenue], vw_monthly_sales_trend[sales_month] )
```

```dax
-- Country view (vw_revenue_by_country)
Country Revenue = SUM ( vw_revenue_by_country[total_revenue] )
Country Orders  = SUM ( vw_revenue_by_country[order_count] )
Countries       = DISTINCTCOUNT ( vw_revenue_by_country[country] )
Revenue per Country Order =
DIVIDE ( [Country Revenue], [Country Orders] )
```

```dax
-- Product view (vw_category_product_performance)
Product Revenue = SUM ( vw_category_product_performance[total_revenue] )
Units Sold      = SUM ( vw_category_product_performance[units_sold] )
Product Orders  = SUM ( vw_category_product_performance[order_count] )

Revenue Share of Category =
DIVIDE (
    [Product Revenue],
    CALCULATE (
        [Product Revenue],
        ALL ( vw_category_product_performance )
    )
)

Top Category Revenue =
MAXX (
    VALUES ( vw_category_product_performance[category] ),
    [Product Revenue]
)
```

## Expected results

The values below were verified against the published Databricks dashboard and
the live Gold views. Use them to confirm a correct Power BI model.

| Check | Expected |
|---|---:|
| `vw_monthly_sales_trend` rows (months) | 38 |
| Total revenue across the monthly view | 29,350,580 |
| Total orders across the monthly view | 27,657 |
| `vw_revenue_by_country` rows (countries) | 7 |
| Total revenue across the country view | 29,355,502 |
| `vw_category_product_performance` rows (products) | 130 |
| Categories | 3 |
| Top 25 product revenue | 20,423,542 |

## Refreshing

- **Import mode:** schedule a refresh in the Power BI service after the
  Databricks job `E-Commerce Lakehouse E2E` (job ID `547191080125462`)
  completes.
- **DirectQuery:** each visual runs against the serverless SQL warehouse, so
  keep the warehouse running or let it auto-start.
- The dashboard definition is committed at
  `Docs/ecommerce_dashboard.lvdash.json` for reference.
