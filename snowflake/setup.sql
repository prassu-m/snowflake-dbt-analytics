-- Snowflake setup for snowflake-dbt-analytics (run once as ACCOUNTADMIN or a setup role).
-- No real account, user or credential values live in this repository.

create warehouse if not exists DBT_WH
    warehouse_size = 'XSMALL'
    auto_suspend = 60
    auto_resume = true;

create database if not exists ANALYTICS;
create schema if not exists ANALYTICS.RAW;
create schema if not exists ANALYTICS.STAGING;
create schema if not exists ANALYTICS.INTERMEDIATE;
create schema if not exists ANALYTICS.MARTS;
create schema if not exists ANALYTICS.SNAPSHOTS;

create role if not exists DBT_ROLE;
grant usage on warehouse DBT_WH to role DBT_ROLE;
grant usage on database ANALYTICS to role DBT_ROLE;
grant all on all schemas in database ANALYTICS to role DBT_ROLE;
grant all on future schemas in database ANALYTICS to role DBT_ROLE;

-- Optional external landing for CSV files instead of dbt seeds:
create file format if not exists ANALYTICS.RAW.CSV_FORMAT
    type = csv
    field_delimiter = ','
    skip_header = 1
    field_optionally_enclosed_by = '"';

create stage if not exists ANALYTICS.RAW.LANDING_STAGE
    file_format = ANALYTICS.RAW.CSV_FORMAT;

-- Example load (parameterize the stage path / cloud URL for your account):
-- copy into ANALYTICS.RAW.RAW_ORDERS
-- from @ANALYTICS.RAW.LANDING_STAGE/raw_orders.csv
-- file_format = (format_name = ANALYTICS.RAW.CSV_FORMAT)
-- on_error = 'abort_statement';
