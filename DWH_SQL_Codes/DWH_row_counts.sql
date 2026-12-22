SELECT 'DimProduct' AS products, COUNT(*) AS total_rows
FROM warehouse."DimProduct"

UNION ALL

SELECT 'DimCustomer', COUNT(*)
FROM warehouse."DimCustomer"

UNION ALL

SELECT 'DimDate', COUNT(*)
FROM warehouse."DimDate"

UNION ALL

SELECT 'FactSales', COUNT(*)
FROM warehouse."FactSales";