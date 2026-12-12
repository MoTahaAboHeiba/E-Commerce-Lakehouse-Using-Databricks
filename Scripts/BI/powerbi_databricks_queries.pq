// ---------------------------------------------------------------------------
// Power BI / Power Query (M) queries for the E-Commerce Lakehouse Gold views.
//
// Databricks SQL warehouse connection (no secrets in this file):
//   Server hostname : dbc-859c054d-8189.cloud.databricks.com
//   HTTP path       : /sql/1.0/warehouses/48c9f5d12f5ab658
//   Catalog         : e-commerce-databricks-project
//   Schema          : gold_layer
//
// In Power BI Desktop use Get Data > Databricks, enter the server hostname and
// HTTP path above, then choose DirectQuery or Import. Authenticate with a
// personal access token or OAuth. Never store the token in this repository.
//
// Each block below is a complete query: paste it into Home > Advanced Editor
// (Transform Data > Advanced Editor) as its own Power Query query.
//
// This workspace is an AWS Databricks workspace, so the queries use
// DatabricksMultiCloud.Catalogs (the "Databricks" connector). If you connect
// through the older Azure Databricks connector, replace
// DatabricksMultiCloud.Catalogs with Databricks.Catalogs; the rest is the same.
// ---------------------------------------------------------------------------


// ===========================================================================
// Query 1: vw_monthly_sales_trend
// Monthly revenue, quantity and order count. One row per calendar month.
// Chart: line (revenue) / column (orders) with Month on the X axis.
// ===========================================================================
let
    Source = DatabricksMultiCloud.Catalogs(
        "dbc-859c054d-8189.cloud.databricks.com",
        "/sql/1.0/warehouses/48c9f5d12f5ab658",
        [Catalog = "e-commerce-databricks-project", Database = "gold_layer"]
    ),
    Catalog = Source{[Name = "e-commerce-databricks-project", Kind = "Database"]}[Data],
    GoldSchema = Catalog{[Name = "gold_layer", Kind = "Schema"]}[Data],
    View = GoldSchema{[Name = "vw_monthly_sales_trend", Kind = "Table"]}[Data],
    Typed = Table.TransformColumnTypes(
        View,
        {
            {"sales_month", type datetime},
            {"total_sales", Int64.Type},
            {"total_quantity", Int64.Type},
            {"order_count", Int64.Type}
        }
    ),
    WithMonth = Table.AddColumn(
        Typed,
        "Month",
        each Date.StartOfMonth([sales_month]),
        type date
    ),
    Result = Table.SelectColumns(
        WithMonth,
        {"Month", "sales_month", "total_sales", "total_quantity", "order_count"}
    )
in
    Result


// ===========================================================================
// Query 2: vw_revenue_by_country
// Revenue and order volume per country. One row per country.
// Chart: filled map or bar chart with country on the axis.
// ===========================================================================
let
    Source = DatabricksMultiCloud.Catalogs(
        "dbc-859c054d-8189.cloud.databricks.com",
        "/sql/1.0/warehouses/48c9f5d12f5ab658",
        [Catalog = "e-commerce-databricks-project", Database = "gold_layer"]
    ),
    Catalog = Source{[Name = "e-commerce-databricks-project", Kind = "Database"]}[Data],
    GoldSchema = Catalog{[Name = "gold_layer", Kind = "Schema"]}[Data],
    View = GoldSchema{[Name = "vw_revenue_by_country", Kind = "Table"]}[Data],
    Typed = Table.TransformColumnTypes(
        View,
        {
            {"country", type text},
            {"total_revenue", Int64.Type},
            {"total_quantity", Int64.Type},
            {"order_count", Int64.Type}
        }
    ),
    Sorted = Table.Sort(Typed, {{"total_revenue", Order.Descending}}),
    Ranked = Table.AddIndexColumn(Sorted, "Revenue Rank", 1, 1, Int64.Type)
in
    Ranked


// ===========================================================================
// Query 3: vw_category_product_performance
// Revenue, units and orders per product, with category and subcategory.
// Chart: bar chart of revenue by category and a table of the top products.
// The view returns 130 products; this query keeps the top 25 by revenue.
// Remove TopN if the report needs the full catalogue.
// ===========================================================================
let
    Source = DatabricksMultiCloud.Catalogs(
        "dbc-859c054d-8189.cloud.databricks.com",
        "/sql/1.0/warehouses/48c9f5d12f5ab658",
        [Catalog = "e-commerce-databricks-project", Database = "gold_layer"]
    ),
    Catalog = Source{[Name = "e-commerce-databricks-project", Kind = "Database"]}[Data],
    GoldSchema = Catalog{[Name = "gold_layer", Kind = "Schema"]}[Data],
    View = GoldSchema{[Name = "vw_category_product_performance", Kind = "Table"]}[Data],
    Typed = Table.TransformColumnTypes(
        View,
        {
            {"category", type text},
            {"subcategory", type text},
            {"product_name", type text},
            {"total_revenue", Int64.Type},
            {"units_sold", Int64.Type},
            {"order_count", Int64.Type}
        }
    ),
    Sorted = Table.Sort(Typed, {{"total_revenue", Order.Descending}}),
    TopN = Table.FirstN(Sorted, 25),
    Ranked = Table.AddIndexColumn(TopN, "Revenue Rank", 1, 1, Int64.Type)
in
    Ranked
