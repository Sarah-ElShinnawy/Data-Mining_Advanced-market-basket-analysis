CREATE SCHEMA IF NOT EXISTS warehouse;

-- 1. Product dimension
CREATE TABLE warehouse."DimProduct" (
    "StockCode" INTEGER PRIMARY KEY,
    "Description" TEXT NOT NULL
);

-- 2. Customer dimension
CREATE TABLE warehouse."DimCustomer" (
    "CustomerKey" INTEGER PRIMARY KEY,
    "CustomerID" VARCHAR(20),
    "Country" TEXT
);

-- 3. Date dimension
CREATE TABLE warehouse."DimDate" (
    "DateKey" INTEGER PRIMARY KEY,
    "FullDate" DATE NOT NULL,
    "Day" INTEGER,
    "MonthNumber" INTEGER,
    "MonthName" VARCHAR(20),
    "Quarter" INTEGER,
    "Year" INTEGER
);

-- 4. Sales fact table
CREATE TABLE warehouse."FactSales" (
    "FactSalesKey" BIGINT PRIMARY KEY,
    "InvoiceNo" VARCHAR(20) NOT NULL,
    "StockCode" INTEGER NOT NULL,
    "CustomerKey" INTEGER NOT NULL,
    "DateKey" INTEGER NOT NULL,
    "InvoiceDateTime" TIMESTAMP,
    "Quantity" INTEGER NOT NULL,
    "UnitPrice" NUMERIC(10,2) NOT NULL,
    "SalesAmount" NUMERIC(12,2) NOT NULL,

    CONSTRAINT fk_sales_product
        FOREIGN KEY ("StockCode")
        REFERENCES warehouse."DimProduct" ("StockCode"),

    CONSTRAINT fk_sales_customer
        FOREIGN KEY ("CustomerKey")
        REFERENCES warehouse."DimCustomer" ("CustomerKey"),

    CONSTRAINT fk_sales_date
        FOREIGN KEY ("DateKey")
        REFERENCES warehouse."DimDate" ("DateKey")
);