# Only the project's own data lake bucket. Buckets created by Dataflow, Dataproc and
# Vertex AI are owned by those services and are not managed here.
resource "google_storage_bucket" "lake" {
  name                        = "gc-job-intel-lake"
  project                     = var.project_id
  location                    = "US-CENTRAL1"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  force_destroy               = false

  soft_delete_policy {
    retention_duration_seconds = 604800
  }

  lifecycle {
    prevent_destroy = true
  }
}
