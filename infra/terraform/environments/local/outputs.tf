output "compliance_region" {
  description = "Verified DSGVO data residency region"
  value       = var.region
}

output "iam_service_accounts" {
  description = "Provisioned least-privilege IAM accounts"
  value       = ["svc-ingest", "svc-spark-etl", "svc-dbt-read"]
}
