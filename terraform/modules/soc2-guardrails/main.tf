variable "tenant_id" {
  type        = string
  description = "Unique identifier for the customer BYOC tenant"
}

variable "soc2_tags" {
  type        = map(string)
  description = "Mandatory compliance tags enforced across all tenant resources"
}

# 1. Customer-Managed KMS Key (SOC 2 CC6.1 - Encryption at Rest)
resource "aws_kms_key" "tenant_cmk" {
  description             = "BYOC CMK for tenant ${var.tenant_id} AI artifacts and telemetry"
  deletion_window_in_days = 7
  enable_key_rotation     = true
  tags                    = var.soc2_tags
}

resource "aws_kms_alias" "tenant_cmk_alias" {
  name          = "alias/byoc-${var.tenant_id}"
  target_key_id = aws_kms_key.tenant_cmk.key_id
}

# 2. Encrypted & Versioned S3 Bucket for Model Weights & Audit Trails (SOC 2 CC6.7 / A1.2)
resource "aws_s3_bucket" "tenant_artifacts" {
  bucket        = "byoc-ai-artifacts-${var.tenant_id}"
  force_destroy = true # Enabled for garage project sandbox cleanup
  tags          = var.soc2_tags
}

resource "aws_s3_bucket_versioning" "artifacts_versioning" {
  bucket = aws_s3_bucket.tenant_artifacts.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts_sse" {
  bucket = aws_s3_bucket.tenant_artifacts.id
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.tenant_cmk.arn
      sse_algorithm     = "aws:kms"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "artifacts_block_public" {
  bucket                  = aws_s3_bucket.tenant_artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

output "kms_key_arn" {
  value = aws_kms_key.tenant_cmk.arn
}

output "artifacts_bucket_name" {
  value = aws_s3_bucket.tenant_artifacts.id
}

