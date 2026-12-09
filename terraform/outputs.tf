# Valeurs à reporter dans le workflow GitHub Actions
output "workload_identity_provider" {
  description = "Fournisseur d'identité à indiquer dans google-github-actions/auth"
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "compte_de_service" {
  description = "Compte de service utilisé par le pipeline"
  value       = google_service_account.pipeline_github.email
}

output "registre_images" {
  description = "Adresse du registre Docker, à utiliser pour nommer l'image"
  value       = "${var.region}-docker.pkg.dev/${var.projet}/${google_artifact_registry_repository.images.repository_id}"
}
