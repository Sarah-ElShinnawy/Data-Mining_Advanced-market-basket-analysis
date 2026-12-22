SELECT COUNT(*) AS missing_products
FROM warehouse."FactSales" f
LEFT JOIN warehouse."DimProduct" p
    ON f."StockCode" = p."StockCode"
WHERE p."StockCode" IS NULL;

SELECT COUNT(*) AS missing_customers
FROM warehouse."FactSales" f
LEFT JOIN warehouse."DimCustomer" c
    ON f."CustomerKey" = c."CustomerKey"
WHERE c."CustomerKey" IS NULL;

SELECT COUNT(*) AS missing_dates
FROM warehouse."FactSales" f
LEFT JOIN warehouse."DimDate" d
    ON f."DateKey" = d."DateKey"
WHERE d."DateKey" IS NULL;