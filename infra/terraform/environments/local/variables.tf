variable "minio_endpoint" {
  type        = string
  description = "Local MinIO S3 API endpoint"
  default     = "localhost:9000"
}

variable "minio_root_user" {
  type        = string
  description = "MinIO root access key"
  default     = "minioadmin"
}

variable "minio_root_password" {
  type        = string
  description = "MinIO root secret key"
  sensitive   = true
  default     = "minioadmin123"
}

variable "region" {
  type        = string
  description = "AWS/MinIO site region locked to Frankfurt for DSGVO compliance"
  default     = "eu-central-1"

  validation {
    condition     = var.region == "eu-central-1"
    error_message = "DSGVO/GDPR Violation: Data residency must remain strictly inside eu-central-1 (Frankfurt)."
  }
}
