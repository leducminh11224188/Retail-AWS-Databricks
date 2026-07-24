variable "aws_region" {
  description = "AWS region shared by this project and the Databricks workspace."
  type        = string
  default     = "ap-southeast-1"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "owner" {
  description = "Owner tag for cost allocation."
  type        = string
}

variable "bucket_suffix" {
  description = "Globally unique suffix used in the S3 bucket name."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,29}$", var.bucket_suffix))
    error_message = "Use 3-30 lowercase letters, digits, or hyphens."
  }
}

variable "notification_email" {
  description = "Email used by SNS and AWS Budgets. Subscription confirmation is required."
  type        = string

  validation {
    condition     = can(regex("^[^@[:space:]]+@[^@[:space:]]+\\.[^@[:space:]]+$", var.notification_email))
    error_message = "notification_email must be a valid email address."
  }
}

variable "monthly_budget_usd" {
  type    = number
  default = 50

  validation {
    condition     = var.monthly_budget_usd > 0
    error_message = "monthly_budget_usd must be positive."
  }
}

variable "databricks_principal_arn" {
  description = "Optional AWS principal ARN supplied by Databricks for S3 role assumption."
  type        = string
  default     = ""
}

variable "databricks_external_id" {
  description = "Optional external ID paired with databricks_principal_arn."
  type        = string
  default     = ""
  sensitive   = true
}
