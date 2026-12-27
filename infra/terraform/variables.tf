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

variable "env" {
  description = "Environment label. Only one environment exists today."
  type        = string
  default     = "prod"
}
