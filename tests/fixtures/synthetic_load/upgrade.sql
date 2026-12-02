CREATE SCHEMA smoke;

CREATE TABLE smoke.daily_sales (
    sku text NOT NULL,
    sale_date date NOT NULL,
    units bigint NOT NULL CHECK (units >= 0),
    PRIMARY KEY (sku, sale_date)
);
