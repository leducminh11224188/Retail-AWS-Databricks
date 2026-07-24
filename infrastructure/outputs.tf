output "bucket_name" {
  value = aws_s3_bucket.lakehouse.id
}

output "validator_function_name" {
  value = aws_lambda_function.validator.function_name
}

output "alerts_topic_arn" {
  value = aws_sns_topic.alerts.arn
}

output "databricks_role_arn" {
  value = nonsensitive(
    local.create_databricks_role ? aws_iam_role.databricks[0].arn : null
  )
}
