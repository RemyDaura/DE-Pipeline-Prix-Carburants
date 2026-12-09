# Les trois datasets du pipeline.
#   raw       : prix bruts chargés chaque matin par ingestion/charger.py
#   analytics : modèles dbt de production (staging, intermédiaires, marts)
#   dbt_dev   : modèles dbt lancés en local pendant le développement
#
# Les droits d'accès (bloc access) ne sont pas décrits ici : ce sont ceux que BigQuery
# donne par défaut, et Terraform les laisse tels quels.

resource "google_bigquery_dataset" "pipeline" {
  for_each = toset(["raw", "analytics", "dbt_dev"])

  dataset_id                      = each.key
  location                        = var.localisation_bigquery
  default_table_expiration_ms     = var.expiration_ms
  default_partition_expiration_ms = var.expiration_ms
  max_time_travel_hours           = "168"

  # Supprimer un dataset avec ses tables doit rester un geste manuel
  delete_contents_on_destroy = false

  # Terraform refuse tout plan qui détruirait un dataset (y compris par erreur de nom)
  lifecycle {
    prevent_destroy = true
  }
}
