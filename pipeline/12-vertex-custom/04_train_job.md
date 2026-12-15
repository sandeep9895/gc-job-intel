# Step 4: Vertex AI custom training job (run 2026-12-15)

Image: `us-central1-docker.pkg.dev/gc-job-intel/gc-ml/ghost:v1`, built with Cloud Build (1m38s).
The first push failed ("artifactregistry.repositories.uploadArtifacts denied"): the build account needed
`roles/artifactregistry.writer` on the `gc-ml` repository only. Granted at repository level, then rebuilt.

Job spec (`job.yaml`, run with `gcloud ai custom-jobs create --region=us-central1 --display-name=ghost-train-v1 --config=job.yaml`):
- machine `n1-standard-4`, 1 replica, command `python train.py`
- service account `vertex-trainer` (BigQuery read on `jobs_curated`, write on one bucket)
- output `gs://gc-job-intel-vertex/ghost-v1/` (model files go to `.../model/`)

A first attempt with `--base-output-dir` was rejected by gcloud before anything ran; that setting
lives in the job file.
