variable "project_id" {
  description = "Google Cloud project ID."
  type        = string
  default     = "gc-job-intel"
}

variable "region" {
  description = "Default region."
  type        = string
  default     = "us-central1"
}

variable "project_number" {
  description = "Numeric project number. Not stored in the repo; pass it with TF_VAR_project_number (see README)."
  type        = string
}

variable "env" {
  description = "Environment label. Only one environment exists today."
  type        = string
  default     = "prod"
}
