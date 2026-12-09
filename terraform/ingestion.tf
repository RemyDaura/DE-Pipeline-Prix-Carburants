# Ingestion sur Cloud Run : socle (API, registre d'images, compte de service du job).
# Le job lui-même et sa planification viendront une fois la première image publiée.

resource "google_project_service" "ingestion" {
  for_each = toset([
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudscheduler.googleapis.com",
  ])

  service            = each.value
  disable_on_destroy = false
}

# Registre des images Docker de l'ingestion
resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "carburants"
  format        = "DOCKER"
  description   = "Images Docker de l'ingestion des prix des carburants"

  # Rester sous les 0,5 Go de stockage gratuit : on garde les 3 dernières images
  cleanup_policy_dry_run = false
  cleanup_policies {
    id     = "garder-3-dernieres"
    action = "KEEP"
    most_recent_versions {
      keep_count = 3
    }
  }
  cleanup_policies {
    id     = "supprimer-les-anciennes"
    action = "DELETE"
    condition {
      older_than = "86400s"
    }
  }

  depends_on = [google_project_service.ingestion]
}

# GitHub Actions construit l'image et la publie dans ce registre
resource "google_artifact_registry_repository_iam_member" "github_ecriture" {
  location   = google_artifact_registry_repository.images.location
  repository = google_artifact_registry_repository.images.name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.pipeline_github.email}"
}

# Compte de service sous lequel tourne le job Cloud Run : uniquement BigQuery
resource "google_service_account" "ingestion_job" {
  account_id   = "ingestion-job"
  display_name = "Job Cloud Run d'ingestion"
}

resource "google_project_iam_member" "ingestion_job" {
  for_each = toset([
    "roles/bigquery.dataEditor",
    "roles/bigquery.jobUser",
  ])

  project = var.projet
  role    = each.value
  member  = "serviceAccount:${google_service_account.ingestion_job.email}"
}
