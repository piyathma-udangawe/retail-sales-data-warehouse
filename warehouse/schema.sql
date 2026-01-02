-- =====================================================
-- Retail Sales Data Warehouse - Star Schema
-- =====================================================

DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_date;

-- =====================
-- Date Dimension
-- =====================
CREATE TABLE dim_date (
    date_key     INT PRIMARY KEY,
    full_date    DATE NOT NULL,
    year         INT NOT NULL,
    quarter      INT NOT NULL,
    month        INT NOT NULL,
    month_name   VARCHAR(20) NOT NULL,
    day          INT NOT NULL,
    day_name     VARCHAR(20) NOT NULL,
    week_of_year INT NOT NULL
);

-- =====================
-- Product Dimension
-- =====================
CREATE TABLE dim_product (
    product_key  SERIAL PRIMARY KEY,
    product_id   VARCHAR(50) UNIQUE NOT NULL,
    product_name VARCHAR(255) NOT NULL,
    category     VARCHAR(100) NOT NULL,
    brand        VARCHAR(100),
    unit_price   NUMERIC(12,2) NOT NULL
);

-- =====================
-- Customer Dimension
-- =====================
CREATE TABLE dim_customer (
    customer_key  SERIAL PRIMARY KEY,
    customer_id   VARCHAR(50) UNIQUE NOT NULL,
    customer_name VARCHAR(255) NOT NULL,
    city          VARCHAR(100),
    country       VARCHAR(100)
);

-- =====================
-- Fact Table: Sales
-- =====================
CREATE TABLE fact_sales (
    sales_key    BIGSERIAL PRIMARY KEY,
    order_id     VARCHAR(50) NOT NULL,
    date_key     INT NOT NULL REFERENCES dim_date(date_key),
    product_key  INT NOT NULL REFERENCES dim_product(product_key),
    customer_key INT NOT NULL REFERENCES dim_customer(customer_key),
    quantity     INT NOT NULL CHECK (quantity > 0),
    sales_amount NUMERIC(14,2) NOT NULL CHECK (sales_amount >= 0)
);

-- =====================
-- Indexes (BI performance)
-- =====================
CREATE INDEX idx_sales_date     ON fact_sales(date_key);
CREATE INDEX idx_sales_product  ON fact_sales(product_key);
CREATE INDEX idx_sales_customer ON fact_sales(customer_key);
