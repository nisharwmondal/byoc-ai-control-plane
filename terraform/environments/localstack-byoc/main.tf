terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region                      = var.aws_region
  access_key                  = "test"
  secret_key                  = "test"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true

  endpoints {
    s3  = "http://localhost:4566"
    kms = "http://localhost:4566"
    sts = "http://localhost:4566"
    iam = "http://localhost:4566"
  }
}

variable "tenant_id" { type = string }
variable "compute_tier" { type = string }
variable "aws_region" { type = string }
variable "soc2_tags" { type = map(string) }

module "soc2_guardrails" {
  source    = "../../modules/soc2-guardrails"
  tenant_id = var.tenant_id
  soc2_tags = var.soc2_tags
}
