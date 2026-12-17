"""Usage : python -m assistant "Quel est le gazole le moins cher à Marseille ?" [--sql]"""
import argparse
import os

from assistant.assistant import repondre


def main() -> None:
    parseur = argparse.ArgumentParser(description="Questions en français sur les prix des carburants")
    parseur.add_argument("question")
    parseur.add_argument("--sql", action="store_true", help="affiche aussi la requête exécutée")
    arguments = parseur.parse_args()

    resultat = repondre(arguments.question, os.environ["GCP_PROJECT_ID"])
    print(resultat.reponse)
    if arguments.sql and resultat.sql:
        print(f"\n--- SQL ({resultat.tentatives} tentative(s), {len(resultat.lignes)} lignes) ---")
        print(resultat.sql)


if __name__ == "__main__":
    main()
