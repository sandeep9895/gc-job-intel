# The topic only. Its three subscriptions were deleted earlier and are not recreated.
resource "google_pubsub_topic" "new_postings" {
  name    = "new-postings"
  project = var.project_id

  lifecycle {
    prevent_destroy = true
  }
}
