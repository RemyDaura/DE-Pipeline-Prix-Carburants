# Workload Identity Federation : GitHub Actions se connecte à Google Cloud sans clé.
# À chaque run, GitHub fournit un jeton signé qui décrit le run (dépôt, branche).
# Google le vérifie et donne en échange un accès temporaire au compte de service.

# API nécessaires à l'échange de jetons
resource "google_project_service" "wif" {
  for_each = toset([
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
  ])

  service            = each.value
  disable_on_destroy = false
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions"
  description               = "Identités des runs GitHub Actions du pipeline"

  depends_on = [google_project_service.wif]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-actions"
  display_name                       = "GitHub Actions (OIDC)"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }

  # Informations du jeton GitHub reprises côté Google
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  # Seuls les runs de ce dépôt, sur la branche main, sont acceptés
  attribute_condition = "assertion.repository == \"${var.depot_github}\" && assertion.ref == \"refs/heads/main\""
}

# Les runs acceptés peuvent agir en tant que compte de service du pipeline
resource "google_service_account_iam_member" "github_wif" {
  service_account_id = google_service_account.pipeline_github.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.depot_github}"
}
