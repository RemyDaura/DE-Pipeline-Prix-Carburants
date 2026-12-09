# Versions de Terraform et du fournisseur Google.
# Le fichier .terraform.lock.hcl, créé par `terraform init`, fixe la version exacte : il est versionné.
terraform {
  required_version = ">= 1.5" # blocs import

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.0"
    }
  }
}

provider "google" {
  project = var.projet
  region  = var.region
}
