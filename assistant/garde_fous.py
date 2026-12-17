"""Garde-fous appliqués au SQL généré par le modèle, avant toute exécution.

Le modèle peut se tromper ou être manipulé par la question. Le SQL n'est donc
jamais exécuté tel quel : il doit être une seule requête de lecture, ne lire que
les deux marts, et il reçoit une limite de lignes. À l'exécution, BigQuery refuse
en plus toute requête qui lirait plus que PLAFOND_OCTETS.
"""
import sqlglot
from sqlglot import exp

DATASET = "analytics"
TABLES_AUTORISEES = {"mart_prix_jour_departement", "mart_stations_13"}
MAX_LIGNES = 100
PLAFOND_OCTETS = 100 * 1024 * 1024  # 100 Mo par requête

# Instructions qui écrivent, modifient ou administrent : refusées partout dans la requête
INTERDITS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.Command,
)


class RequeteRefusee(ValueError):
    """Le SQL proposé ne respecte pas les garde-fous."""


def verifier_sql(sql: str, projet: str) -> str:
    """Contrôle le SQL et renvoie la version à exécuter (avec une limite de lignes)."""
    try:
        instructions = [i for i in sqlglot.parse(sql, read="bigquery") if i is not None]
    except sqlglot.errors.ParseError as erreur:
        raise RequeteRefusee(f"SQL illisible : {erreur}") from erreur

    if len(instructions) != 1:
        raise RequeteRefusee("Une seule requête est autorisée.")
    requete = instructions[0]

    if not isinstance(requete, exp.Query):
        raise RequeteRefusee("Seules les requêtes de lecture (SELECT) sont autorisées.")
    for noeud in requete.walk():
        if isinstance(noeud, INTERDITS):
            raise RequeteRefusee(f"Instruction interdite : {type(noeud).__name__}.")

    noms_cte = {cte.alias_or_name for cte in requete.find_all(exp.CTE)}
    for table in requete.find_all(exp.Table):
        if not table.db and table.name in noms_cte:
            continue  # référence à une sous-requête nommée (WITH ...)
        if table.name not in TABLES_AUTORISEES:
            raise RequeteRefusee(f"Table non autorisée : {table.sql(dialect='bigquery')}.")
        if table.db != DATASET or table.catalog not in ("", projet):
            raise RequeteRefusee(
                f"Écris la table en entier : `{projet}.{DATASET}.{table.name}`."
            )

    limite = requete.args.get("limit")
    valeur = limite.expression if limite is not None else None
    if not (isinstance(valeur, exp.Literal) and valeur.is_int and int(valeur.this) <= MAX_LIGNES):
        requete = requete.limit(MAX_LIGNES, copy=True)

    return requete.sql(dialect="bigquery")
