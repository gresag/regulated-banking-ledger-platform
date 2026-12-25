terraform {
  required_version = ">= 1.6.0"

  required_providers {
    minio = {
      source  = "aminueza/minio"
      version = "~> 3.0"
    }
  }
}

provider "minio" {
  minio_server   = var.minio_endpoint
  minio_user     = var.minio_root_user
  minio_password = var.minio_root_password
  minio_region   = var.region
  minio_ssl      = false
}

module "minio_lakehouse" {
  source = "../../modules/minio_lakehouse"
  region = var.region
}
