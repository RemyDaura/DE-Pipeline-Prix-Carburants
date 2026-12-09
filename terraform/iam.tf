# Compte de service utilisé par GitHub Actions, et ses deux rôles sur le projet :
# écrire dans les tables (dataEditor) et lancer des requêtes et chargements (jobUser).

resource "google_service_account" "pipeline_github" {
  account_id   = "pipeline-github"
  display_name = "Pipeline GitHub Actions"

  # Supprimer ce compte arrêterait le pipeline : Terraform refuse de le détruire
  lifecycle {
    prevent_destroy = true
  }
}

resource "google_project_iam_member" "pipeline_github" {
  for_each = toset([
    "roles/bigquery.dataEditor",
    "roles/bigquery.jobUser",
  ])

  project = var.projet
  role    = each.value
  member  = "serviceAccount:${google_service_account.pipeline_github.email}"
}
