locals {
  project     = "retail-demand-lakehouse"
  bucket_name = "${local.project}-${var.environment}-${var.bucket_suffix}"
  common_tags = {
    project     = local.project
    environment = var.environment
    owner       = var.owner
    managed-by  = "terraform"
  }
  create_databricks_role = (
    var.databricks_principal_arn != "" && var.databricks_external_id != ""
  )
}

resource "aws_s3_bucket" "lakehouse" {
  bucket        = local.bucket_name
  force_destroy = false
}

resource "aws_s3_bucket_public_access_block" "lakehouse" {
  bucket                  = aws_s3_bucket.lakehouse.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  rule {
    id     = "archive-retention"
    status = "Enabled"
    filter { prefix = "archive/" }
    transition {
      days          = 30
      storage_class = "STANDARD_IA"
    }
    expiration { days = 90 }
    noncurrent_version_expiration { noncurrent_days = 30 }
  }

  rule {
    id     = "rejected-retention"
    status = "Enabled"
    filter { prefix = "rejected/" }
    expiration { days = 30 }
    noncurrent_version_expiration { noncurrent_days = 30 }
  }

  depends_on = [aws_s3_bucket_versioning.lakehouse]
}

data "archive_file" "validator" {
  type        = "zip"
  source_file = "${path.module}/lambda/file_validator.py"
  output_path = "${path.module}/file_validator.zip"
}

resource "aws_iam_role" "validator" {
  name = "${local.project}-${var.environment}-validator"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "validator" {
  role = aws_iam_role.validator.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:GetObjectTagging", "s3:DeleteObject", "s3:PutObjectTagging"]
        Resource = "${aws_s3_bucket.lakehouse.arn}/landing/*"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:PutObjectTagging"]
        Resource = "${aws_s3_bucket.lakehouse.arn}/rejected/*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.validator.arn}:*"
      }
    ]
  })
}

resource "aws_cloudwatch_log_group" "validator" {
  name              = "/aws/lambda/${local.project}-${var.environment}-validator"
  retention_in_days = 14
}

resource "aws_lambda_function" "validator" {
  function_name    = "${local.project}-${var.environment}-validator"
  filename         = data.archive_file.validator.output_path
  source_code_hash = data.archive_file.validator.output_base64sha256
  role             = aws_iam_role.validator.arn
  handler          = "file_validator.handler"
  runtime          = "python3.11"
  memory_size      = 256
  timeout          = 30

  environment {
    variables = {
      LANDING_PREFIX  = "landing/"
      REJECTED_PREFIX = "rejected/"
      MAX_FILE_BYTES  = "104857600"
    }
  }

  depends_on = [aws_cloudwatch_log_group.validator]
}

resource "aws_lambda_permission" "allow_s3" {
  statement_id   = "AllowS3Invoke"
  action         = "lambda:InvokeFunction"
  function_name  = aws_lambda_function.validator.function_name
  principal      = "s3.amazonaws.com"
  source_arn     = aws_s3_bucket.lakehouse.arn
  source_account = data.aws_caller_identity.current.account_id
}

resource "aws_s3_bucket_notification" "landing" {
  bucket = aws_s3_bucket.lakehouse.id
  lambda_function {
    lambda_function_arn = aws_lambda_function.validator.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "landing/"
  }
  depends_on = [aws_lambda_permission.allow_s3]
}

data "aws_caller_identity" "current" {}

resource "aws_sns_topic" "alerts" {
  name = "${local.project}-${var.environment}-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.notification_email
}

resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  alarm_name          = "${local.project}-${var.environment}-lambda-errors"
  alarm_description   = "Validator Lambda reported one or more errors."
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 300
  statistic           = "Sum"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  dimensions = {
    FunctionName = aws_lambda_function.validator.function_name
  }
}

resource "aws_budgets_budget" "monthly" {
  name         = "${local.project}-${var.environment}"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  dynamic "notification" {
    for_each = toset([50, 80, 100])
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = notification.value == 100 ? "ACTUAL" : "FORECASTED"
      subscriber_email_addresses = [var.notification_email]
    }
  }
}

# Stage 5 will attach a Databricks trigger target. It remains disabled to avoid
# a schedule that invokes compute before the Databricks job exists.
resource "aws_cloudwatch_event_rule" "daily_pipeline" {
  name                = "${local.project}-${var.environment}-daily"
  description         = "Reserved daily schedule for the Databricks workflow."
  schedule_expression = "cron(0 1 * * ? *)"
  state               = "DISABLED"
}

resource "aws_iam_role" "databricks" {
  count = local.create_databricks_role ? 1 : 0
  name  = "${local.project}-${var.environment}-databricks"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = var.databricks_principal_arn }
      Action    = "sts:AssumeRole"
      Condition = { StringEquals = { "sts:ExternalId" = var.databricks_external_id } }
    }]
  })
}

resource "aws_iam_role_policy" "databricks_s3" {
  count = local.create_databricks_role ? 1 : 0
  role  = aws_iam_role.databricks[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:GetBucketLocation"]
        Resource = aws_s3_bucket.lakehouse.arn
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject", "s3:PutObject", "s3:DeleteObject",
          "s3:GetObjectTagging", "s3:AbortMultipartUpload"
        ]
        Resource = "${aws_s3_bucket.lakehouse.arn}/*"
      }
    ]
  })
}
