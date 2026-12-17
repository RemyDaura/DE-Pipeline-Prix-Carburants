"""Assistant qui répond en français aux questions sur les prix des carburants.

1. Gemini traduit la question en SQL BigQuery, à partir de la description des marts.
2. Les garde-fous contrôlent ce SQL ; BigQuery l'exécute avec un plafond de volume lu.
3. Gemini rédige la réponse à partir des seules lignes obtenues.

En cas de SQL refusé ou en erreur, le modèle a droit à une seconde tentative,
avec le message d'erreur sous les yeux.
"""
import json
import os
from concurrent.futures import TimeoutError as DelaiDepasse
from dataclasses import dataclass, field

from google import genai
from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery
from google.genai import errors as erreurs_gemini
from google.genai import types
from pydantic import BaseModel

from assistant.garde_fous import (
    DATASET,
    MAX_LIGNES,
    PLAFOND_OCTETS,
    TABLES_AUTORISEES,
    RequeteRefusee,
    verifier_sql,
)

MODELE = os.environ.get("ASSISTANT_MODELE", "gemini-3.1-flash-lite")
# Mode par défaut : Vertex AI, avec les identifiants Google (aucune clé).
# Mode de secours : API Gemini d'AI Studio si GEMINI_API_KEY est définie dans la session
# (jamais dans le dépôt).
CLE_AI_STUDIO = "GEMINI_API_KEY"
REGION_MODELE = os.environ.get("ASSISTANT_REGION", "global")
TENTATIVES = 2

# Ce que le schéma BigQuery ne dit pas : le sens des colonnes et des lignes
NOTES_METIER = {
    "mart_prix_jour_departement": (
        "Une ligne par jour, département et carburant. Prix en euros par litre. "
        "Seuls les prix récents (30 jours maximum) et non suspects sont pris en compte. "
        "prix_moyen : moyenne du département ; nb_stations : stations prises en compte ; "
        "prix_moyen_national : moyenne nationale exacte (pondérée par le nombre de stations) ; "
        "ecart_au_national : écart du département à la moyenne nationale (positif = plus cher). "
        "Pour une moyenne sur la France, utiliser prix_moyen_national (identique sur toutes "
        "les lignes d'un même jour et carburant), jamais la moyenne des prix_moyen."
    ),
    "mart_stations_13": (
        "Stations des Bouches-du-Rhône (département 13) uniquement, au dernier jour disponible "
        "uniquement. Une ligne par station et par carburant. Prix en euros par litre. "
        "rang : classement sur tout le département (1 = la moins chère pour ce carburant, "
        "ex aequo possibles) ; ne pas l'utiliser pour une ville ou une partie du département, "
        "comparer alors le prix au minimum calculé sur ce périmètre. "
        "ville est écrite telle que dans la source : comparer avec LOWER(ville). "
        "horaires_automate_24_24 indique un automate accessible 24 h/24."
    ),
}

CONSIGNES_SQL = """Tu traduis des questions en français en une requête SQL BigQuery (GoogleSQL).
Règles :
- Une seule requête SELECT, sur les tables décrites ci-dessous et aucune autre.
- Écris toujours les tables en entier, entre accents graves : `{projet}.{dataset}.nom_de_table`.
- Sans précision de date dans la question, utilise le dernier jour disponible (MAX(jour)).
- Sélectionne toujours la colonne jour, pour que la réponse puisse dater les chiffres.
- Ne coupe jamais des ex aequo avec LIMIT : pour « la moins chère » ou « la plus chère »,
  garde toutes les lignes dont le prix est égal au minimum (ou au maximum) du périmètre demandé.
- Arrondis les prix à 3 décimales. Au plus {max_lignes} lignes.
- Si la question ne porte pas sur les prix des carburants en France, ou si ces tables
  ne permettent pas d'y répondre, mets hors_sujet à true et explique pourquoi.

Tables :
{description}"""

CONSIGNES_REPONSE = """Tu réponds en français, en quelques phrases, à une question sur les prix
des carburants en France. Tu t'appuies uniquement sur les lignes de résultat fournies :
n'invente aucun chiffre et ne complète pas avec tes connaissances. Donne les prix en euros
par litre, et précise le jour des données quand il figure dans les résultats.
Si les résultats sont vides, dis simplement qu'aucune donnée ne répond à la question."""


class Proposition(BaseModel):
    """Réponse structurée attendue du modèle pour l'étape SQL."""

    hors_sujet: bool
    explication: str
    sql: str


@dataclass
class Resultat:
    question: str
    reponse: str
    sql: str | None = None
    lignes: list[dict] = field(default_factory=list)
    tentatives: int = 0


def decrire_marts(client: bigquery.Client, projet: str) -> str:
    """Description des marts pour le modèle : colonnes réelles, valeurs utiles, sens métier."""
    blocs = []
    for nom in sorted(TABLES_AUTORISEES):
        table = client.get_table(f"{projet}.{DATASET}.{nom}")
        colonnes = ", ".join(f"{c.name} ({c.field_type})" for c in table.schema)
        blocs.append(f"`{projet}.{DATASET}.{nom}` : {NOTES_METIER[nom]}\nColonnes : {colonnes}")

    lignes = client.query(
        f"select array_agg(distinct carburant order by carburant) as carburants, "
        f"min(jour) as premier_jour, max(jour) as dernier_jour "
        f"from `{projet}.{DATASET}.mart_prix_jour_departement`"
    ).result()
    infos = next(iter(lignes))
    blocs.append(
        f"Valeurs de carburant : {', '.join(infos.carburants)}. "
        f"Jours disponibles : du {infos.premier_jour} au {infos.dernier_jour}."
    )
    return "\n\n".join(blocs)


def proposer_sql(
    ia: genai.Client, question: str, consignes: str, erreur: str | None = None
) -> Proposition:
    """Demande au modèle une requête SQL (ou un refus motivé) pour la question."""
    contenu = f"Question : {question}"
    if erreur:
        contenu += f"\n\nTa requête précédente a été refusée : {erreur}\nCorrige-la."
    reponse = ia.models.generate_content(
        model=MODELE,
        contents=contenu,
        config=types.GenerateContentConfig(
            system_instruction=consignes,
            temperature=0,
            response_mime_type="application/json",
            response_schema=Proposition,
        ),
    )
    return reponse.parsed


def executer(client: bigquery.Client, sql: str) -> list[dict]:
    """Exécute la requête contrôlée ; BigQuery refuse tout dépassement du plafond."""
    config = bigquery.QueryJobConfig(
        maximum_bytes_billed=PLAFOND_OCTETS,
        labels={"usage": "assistant"},
    )
    lignes = client.query(sql, job_config=config).result(timeout=60)
    return [dict(ligne) for ligne in lignes]


def rediger(ia: genai.Client, question: str, sql: str, lignes: list[dict]) -> str:
    """Rédige la réponse en français à partir des seules lignes obtenues."""
    contenu = (
        f"Question : {question}\n\nRequête exécutée :\n{sql}\n\n"
        f"Résultats ({len(lignes)} lignes) :\n{json.dumps(lignes, ensure_ascii=False, default=str)}"
    )
    try:
        reponse = ia.models.generate_content(
            model=MODELE,
            contents=contenu,
            config=types.GenerateContentConfig(system_instruction=CONSIGNES_REPONSE, temperature=0),
        )
    except erreurs_gemini.APIError as erreur:
        # Les chiffres sont déjà là : on les montre tels quels plutôt que de tout perdre
        brut = "\n".join(json.dumps(ligne, ensure_ascii=False, default=str) for ligne in lignes)
        return f"(Rédaction indisponible : {erreur.code} {erreur.status}.) Résultats bruts :\n{brut}"
    return reponse.text.strip()


def creer_client_ia(projet: str) -> genai.Client:
    """Client Gemini : AI Studio si une clé est fournie dans la session, sinon Vertex AI."""
    cle = os.environ.get(CLE_AI_STUDIO)
    if cle:
        return genai.Client(api_key=cle)
    return genai.Client(vertexai=True, project=projet, location=REGION_MODELE)


def repondre(question: str, projet: str) -> Resultat:
    """Chaîne complète : question, SQL contrôlé, exécution, réponse rédigée."""
    client = bigquery.Client(project=projet)
    ia = creer_client_ia(projet)
    consignes = CONSIGNES_SQL.format(
        projet=projet,
        dataset=DATASET,
        max_lignes=MAX_LIGNES,
        description=decrire_marts(client, projet),
    )

    erreur = None
    for tentative in range(1, TENTATIVES + 1):
        try:
            proposition = proposer_sql(ia, question, consignes, erreur)
        except erreurs_gemini.APIError as probleme:
            return Resultat(
                question,
                f"Le modèle est indisponible : {probleme.code} {probleme.status}.",
                tentatives=tentative,
            )
        if proposition.hors_sujet:
            return Resultat(question, proposition.explication.strip(), tentatives=tentative)
        try:
            sql = verifier_sql(proposition.sql, projet)
            lignes = executer(client, sql)
        except RequeteRefusee as refus:
            erreur = str(refus)
            continue
        except (GoogleAPICallError, DelaiDepasse) as probleme:
            # Erreur BigQuery : colonne inconnue, plafond de volume dépassé, délai...
            erreur = str(probleme)
            continue
        return Resultat(question, rediger(ia, question, sql, lignes), sql, lignes, tentative)

    return Resultat(
        question,
        f"Je n'ai pas réussi à construire une requête valable. Dernière erreur : {erreur}",
        tentatives=TENTATIVES,
    )
