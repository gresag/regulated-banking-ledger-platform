terraform {
  required_providers {
    minio = {
      source  = "aminueza/minio"
      version = "~> 3.0"
    }
  }
}

variable "region" {
  type = string
}

resource "minio_s3_bucket" "bronze" {
  bucket = "bronze"
  acl    = "private"
}

resource "minio_s3_bucket" "silver" {
  bucket = "silver"
  acl    = "private"
}

resource "minio_s3_bucket" "gold" {
  bucket = "gold"
  acl    = "private"
}

resource "minio_s3_bucket" "quarantine" {
  bucket = "quarantine"
  acl    = "private"
}

resource "minio_s3_bucket" "audit_logs" {
  bucket         = "audit-logs"
  acl            = "private"
  object_locking = true
}
