terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  # State is local and git-ignored for now. To move it to a versioned GCS bucket,
  # create the bucket first (see README, "Remote state"), then uncomment this block
  # and run `terraform init -migrate-state`.
  #
  # backend "gcs" {
  #   bucket = "gc-job-intel-tfstate"
  #   prefix = "gc-job-intel/terraform"
  # }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
