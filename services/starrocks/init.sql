-- 1. Create External Catalog pointing to Nessie Iceberg REST API
CREATE EXTERNAL CATALOG IF NOT EXISTS nessie_iceberg
PROPERTIES (
  "type"                            = "iceberg",
  "iceberg.catalog.type"            = "rest",
  "iceberg.catalog.uri"             = "http://nessie:19120/iceberg",
  "aws.s3.endpoint"                 = "http://minio:9000",
  "aws.s3.access_key"               = "admin",
  "aws.s3.secret_key"               = "minio_secret_2025",
  "aws.s3.enable_path_style_access" = "true",
  "aws.s3.enable_ssl"               = "false",
  "aws.s3.region"                   = "us-east-1"
);

-- 2. Create StarRocks native scratch database for fast OlapTable work
CREATE DATABASE IF NOT EXISTS sr_analytics;

