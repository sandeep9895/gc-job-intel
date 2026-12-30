# The private Cloud Run demo (see ../../demo) and what it needs. Everything here already exists: it was
# created with demo/deploy.sh and gcloud on 2026-12-29, and the import blocks in imports.tf adopt it.

# Only the three APIs the deploy turned on. Other enabled APIs are not managed here.
locals {
  demo_apis = ["run.googleapis.com", "artifactregistry.googleapis.com", "cloudbuild.googleapis.com"]
}

resource "google_project_service" "demo" {
  for_each = toset(local.demo_apis)

  project            = var.project_id
  service            = each.key
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "demo" {
  project       = var.project_id
  location      = var.region
  repository_id = "gc-job-intel-demo"
  format        = "DOCKER"

  depends_on = [google_project_service.demo]
}

# Cloud Build runs as the Compute Engine default account in this project. It only needs to write
# images into this one repository, so the grant is on the repository, not the project.
resource "google_artifact_registry_repository_iam_member" "build_writes_images" {
  project    = var.project_id
  location   = var.region
  repository = google_artifact_registry_repository.demo.repository_id
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${var.project_number}-compute@developer.gserviceaccount.com"
}

# Private: no invoker binding is declared, so only project members with Cloud Run access can call it.
resource "google_cloud_run_v2_service" "demo" {
  project             = var.project_id
  location            = var.region
  name                = "gc-job-intel-demo"
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = true

  # Google fills these service-level values in when gcloud deploys; stating them keeps the plan clean.
  scaling {
    min_instance_count    = 0
    manual_instance_count = 0
  }

  template {
    service_account = google_service_account.sa["demo-runner"].email
    timeout         = "60s"

    scaling {
      min_instance_count = 0
      max_instance_count = 2
    }

    containers {
      image = "${var.region}-docker.pkg.dev/${var.project_id}/gc-job-intel-demo/gc-job-intel-demo:6639586"

      resources {
        limits = {
          cpu    = "1000m"
          memory = "512Mi"
        }
        cpu_idle          = true
        startup_cpu_boost = true
      }
    }
  }

  # demo/deploy.sh pushes a new image tag on every deploy, and gcloud sets client fields.
  # Terraform adopts the service but does not fight the script over these.
  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }

  depends_on = [google_project_service.demo]
}
