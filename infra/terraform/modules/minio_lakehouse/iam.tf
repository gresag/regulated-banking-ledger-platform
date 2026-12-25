# 1. svc-ingest: Write-only to bronze/*
resource "minio_iam_user" "svc_ingest" {
  name          = "svc-ingest"
  # checkov:skip=CKV_SECRET_6:Local Kind cluster dev secret
  secret        = "ingest-secret-key-2026"
  force_destroy = true
}

resource "minio_iam_policy" "ingest_policy" {
  name = "policy-svc-ingest"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = ["arn:aws:s3:::bronze/*"]
      }
    ]
  })
}

resource "minio_iam_user_policy_attachment" "ingest_attach" {
  user_name   = minio_iam_user.svc_ingest.name
  policy_name = minio_iam_policy.ingest_policy.name
}

# 2. svc-spark-etl: Read bronze/*; Write silver/*, quarantine/*, audit-logs/*
resource "minio_iam_user" "svc_spark_etl" {
  name          = "svc-spark-etl"
  # checkov:skip=CKV_SECRET_6:Local Kind cluster dev secret
  secret        = "spark-etl-secret-key-2026"
  force_destroy = true
}

resource "minio_iam_policy" "spark_etl_policy" {
  name = "policy-svc-spark-etl"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = ["arn:aws:s3:::bronze"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["arn:aws:s3:::bronze/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = [
          "arn:aws:s3:::silver/*",
          "arn:aws:s3:::quarantine/*",
          "arn:aws:s3:::audit-logs/*"
        ]
      }
    ]
  })
}

resource "minio_iam_user_policy_attachment" "spark_etl_attach" {
  user_name   = minio_iam_user.svc_spark_etl.name
  policy_name = minio_iam_policy.spark_etl_policy.name
}

# 3. svc-dbt-read: Read silver/*; Write gold/*, audit-logs/*
resource "minio_iam_user" "svc_dbt_read" {
  name          = "svc-dbt-read"
  # checkov:skip=CKV_SECRET_6:Local Kind cluster dev secret
  secret        = "dbt-read-secret-key-2026"
  force_destroy = true
}

resource "minio_iam_policy" "dbt_read_policy" {
  name = "policy-svc-dbt-read"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = ["arn:aws:s3:::silver"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["arn:aws:s3:::silver/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = [
          "arn:aws:s3:::gold/*",
          "arn:aws:s3:::audit-logs/*"
        ]
      }
    ]
  })
}

resource "minio_iam_user_policy_attachment" "dbt_read_attach" {
  user_name   = minio_iam_user.svc_dbt_read.name
  policy_name = minio_iam_policy.dbt_read_policy.name
}
