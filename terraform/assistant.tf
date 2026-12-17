# Assistant en langage naturel : accès aux modèles Gemini de Vertex AI.
# Le modèle transforme une question en SQL sur les marts, puis rédige la réponse.

resource "google_project_service" "assistant" {
  service            = "aiplatform.googleapis.com"
  disable_on_destroy = false
}
