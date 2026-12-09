variable "projet" {
  description = "Identifiant du projet Google Cloud"
  type        = string
  default     = "carburants-pipeline"
}

variable "region" {
  description = "Région par défaut des ressources régionales"
  type        = string
  default     = "europe-west1"
}

variable "localisation_bigquery" {
  description = "Localisation des datasets BigQuery (multirégion)"
  type        = string
  default     = "EU"
}

variable "expiration_ms" {
  description = "Expiration par défaut des tables et partitions : 60 jours, imposés par le bac à sable BigQuery"
  type        = number
  default     = 5184000000
}

variable "depot_github" {
  description = "Seul dépôt GitHub autorisé à se connecter au projet (propriétaire/nom)"
  type        = string
  default     = "RemyDaura/DE-Pipeline-Prix-Carburants"
}
