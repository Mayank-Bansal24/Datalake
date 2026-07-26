-- Drop and recreate catalog with explicit credential settings
-- aws.s3.use_instance_profile=false forces StarRocks to use the provided
-- access_key/secret_key instead of falling back to the AWS credential chain
DROP CATALOG IF EXISTS nessie_iceberg;

CREATE EXTERNAL CATALOG nessie_iceberg
PROPERTIES (
  "type"                              = "iceberg",
  "iceberg.catalog.type"              = "rest",
  "iceberg.catalog.uri"               = "http://nessie:19120/iceberg",
  "aws.s3.endpoint"                   = "http://minio:9000",
  "aws.s3.access_key"                 = "admin",
  "aws.s3.secret_key"                 = "minio_secret_2025",
  "aws.s3.enable_path_style_access"   = "true",
  "aws.s3.enable_ssl"                 = "false",
  "aws.s3.region"                     = "us-east-1",
  "aws.s3.use_instance_profile"       = "false"
);

-- Native StarRocks scratch database for analyst write-back
CREATE DATABASE IF NOT EXISTS sr_analytics;
