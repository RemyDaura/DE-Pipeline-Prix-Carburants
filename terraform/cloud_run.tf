# Job Cloud Run d'ingestion et sa planification quotidienne.

resource "google_cloud_run_v2_job" "ingestion" {
  name     = "ingestion"
  location = var.region

  template {
    task_count = 1

    template {
      service_account = google_service_account.ingestion_job.email
      max_retries     = 1
      timeout         = "600s"

      containers {
        # Image de départ ; ensuite, GitHub Actions déploie chaque nouvelle image
        image = "${google_artifact_registry_repository.images.location}-docker.pkg.dev/${var.projet}/${google_artifact_registry_repository.images.repository_id}/ingestion:latest"

        env {
          name  = "GCP_PROJECT_ID"
          value = var.projet
        }

        resources {
          limits = {
            cpu    = "1"
            memory = "1Gi"
          }
        }
      }
    }
  }

  lifecycle {
    # L'image est mise à jour par GitHub Actions à chaque construction :
    # Terraform ne doit pas revenir à l'image de départ.
    ignore_changes = [
      template[0].template[0].containers[0].image,
      client,
      client_version,
    ]
  }

  depends_on = [google_project_service.ingestion]
}

# GitHub Actions peut déployer une nouvelle image sur ce job...
resource "google_cloud_run_v2_job_iam_member" "github_deploiement" {
  location = google_cloud_run_v2_job.ingestion.location
  name     = google_cloud_run_v2_job.ingestion.name
  role     = "roles/run.developer"
  member   = "serviceAccount:${google_service_account.pipeline_github.email}"
}

# ...en le faisant tourner sous le compte de service du job
resource "google_service_account_iam_member" "github_utilise_ingestion_job" {
  service_account_id = google_service_account.ingestion_job.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.pipeline_github.email}"
}

# Compte de service de Cloud Scheduler : il n'a que le droit de lancer le job
resource "google_service_account" "planificateur" {
  account_id   = "planificateur"
  display_name = "Cloud Scheduler : lancement de l'ingestion"
}

resource "google_cloud_run_v2_job_iam_member" "planificateur" {
  location = google_cloud_run_v2_job.ingestion.location
  name     = google_cloud_run_v2_job.ingestion.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.planificateur.email}"
}

# Chaque matin à 6 h, heure de Paris, avant le workflow GitHub de 6 h 17
resource "google_cloud_scheduler_job" "ingestion" {
  name      = "ingestion-quotidienne"
  region    = var.region
  schedule  = "0 6 * * *"
  time_zone = "Europe/Paris"

  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/${google_cloud_run_v2_job.ingestion.id}:run"

    oauth_token {
      service_account_email = google_service_account.planificateur.email
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }

  depends_on = [google_cloud_run_v2_job_iam_member.planificateur]
}
