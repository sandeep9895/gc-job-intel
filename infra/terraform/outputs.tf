output "dataset_ids" {
  description = "BigQuery datasets managed here."
  value       = sort(keys(google_bigquery_dataset.dataset))
}

output "lake_bucket" {
  description = "Data lake bucket."
  value       = google_storage_bucket.lake.name
}

output "topic" {
  description = "Pub/Sub topic."
  value       = google_pubsub_topic.new_postings.name
}

output "service_account_emails" {
  description = "Service accounts managed here."
  value       = { for k, v in google_service_account.sa : k => v.email }
}
