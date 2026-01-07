-- =====================================================
-- 00_CREATE_TABLES.sql
-- Purpose: Create database schema for BI Global Sales
-- Run this FIRST before importing CSV data
-- =====================================================

-- Use the database
USE bi_global_sales;

-- =====================================================
-- DROP EXISTING TABLES (if they exist)
-- =====================================================

DROP TABLE IF EXISTS sales_raw;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS countries;

-- =====================================================
-- CREATE DIMENSION TABLES
-- =====================================================

-- -----------------------------------------------------
-- PRODUCTS TABLE
-- -----------------------------------------------------
CREATE TABLE products (
    ProductID INT PRIMARY KEY,
    ProductName VARCHAR(255) NOT NULL,
    Brand VARCHAR(100) NOT NULL,
    Category VARCHAR(100) NOT NULL,
    Subcategory VARCHAR(100) NOT NULL,
    SeasonalPeak VARCHAR(10) NOT NULL,
    BasePrice DECIMAL(10, 2) NOT NULL,
    CostPrice DECIMAL(10, 2) NOT NULL,
    INDEX idx_category (Category),
    INDEX idx_brand (Brand),
    INDEX idx_seasonal_peak (SeasonalPeak)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------
-- COUNTRIES TABLE
-- -----------------------------------------------------
CREATE TABLE countries (
    CountryCode VARCHAR(10) PRIMARY KEY,
    CountryName VARCHAR(100) NOT NULL,
    Region VARCHAR(50) NOT NULL,
    MarketType VARCHAR(50) NOT NULL,
    INDEX idx_region (Region),
    INDEX idx_market_type (MarketType)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------
-- CUSTOMERS TABLE
-- -----------------------------------------------------
CREATE TABLE customers (
    CustomerID INT PRIMARY KEY,
    CustomerType VARCHAR(50) NOT NULL,
    CountryCode VARCHAR(10) NOT NULL,
    INDEX idx_customer_type (CustomerType),
    INDEX idx_country (CountryCode),
    FOREIGN KEY (CountryCode) REFERENCES countries(CountryCode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------
-- SALES_RAW TABLE (Fact Table with Raw Data)
-- -----------------------------------------------------
CREATE TABLE sales_raw (
    TransactionID INT PRIMARY KEY,
    Date DATE NOT NULL,
    CountryCode VARCHAR(10),
    ProductID INT,
    Quantity INT,
    UnitPrice DECIMAL(10, 2),
    CostPrice DECIMAL(10, 2),
    CustomerID INT,
    Channel VARCHAR(50),
    INDEX idx_date (Date),
    INDEX idx_country (CountryCode),
    INDEX idx_product (ProductID),
    INDEX idx_customer (CustomerID),
    INDEX idx_channel (Channel),
    FOREIGN KEY (CountryCode) REFERENCES countries(CountryCode),
    FOREIGN KEY (ProductID) REFERENCES products(ProductID),
    FOREIGN KEY (CustomerID) REFERENCES customers(CustomerID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- =====================================================
-- VERIFY TABLES CREATED
-- =====================================================

SHOW TABLES;

SELECT 
    TABLE_NAME, 
    TABLE_ROWS, 
    CREATE_TIME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = 'bi_global_sales'
AND TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_NAME;

-- =====================================================
-- READY FOR DATA IMPORT
-- Next step: Import CSV files using Table Data Import Wizard
-- =====================================================