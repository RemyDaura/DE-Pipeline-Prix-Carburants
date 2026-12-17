import pytest

from assistant.garde_fous import MAX_LIGNES, RequeteRefusee, verifier_sql

PROJET = "projet-test"
MART = f"`{PROJET}.analytics.mart_prix_jour_departement`"


def test_accepte_une_lecture_et_ajoute_une_limite():
    sql = verifier_sql(f"select jour, prix_moyen from {MART}", PROJET)
    assert sql.endswith(f"LIMIT {MAX_LIGNES}")


def test_garde_une_limite_plus_petite():
    sql = verifier_sql(f"select * from {MART} limit 5", PROJET)
    assert sql.endswith("LIMIT 5")


def test_abaisse_une_limite_trop_grande():
    sql = verifier_sql(f"select * from {MART} limit 5000", PROJET)
    assert sql.endswith(f"LIMIT {MAX_LIGNES}")


def test_accepte_une_sous_requete_nommee():
    sql = verifier_sql(
        f"with d as (select max(jour) as jour from {MART}) "
        f"select m.* from {MART} as m join d on m.jour = d.jour",
        PROJET,
    )
    assert "mart_prix_jour_departement" in sql


def test_accepte_la_table_sans_le_projet():
    verifier_sql("select * from analytics.mart_stations_13", PROJET)


@pytest.mark.parametrize(
    "sql",
    [
        f"delete from {MART} where true",
        f"drop table {MART}",
        f"insert into {MART} (jour) values ('2026-01-01')",
        f"update {MART} set prix_moyen = 0 where true",
        f"create table `{PROJET}.analytics.copie` as select * from {MART}",
    ],
)
def test_refuse_les_ecritures(sql):
    with pytest.raises(RequeteRefusee):
        verifier_sql(sql, PROJET)


def test_refuse_plusieurs_requetes():
    with pytest.raises(RequeteRefusee, match="Une seule"):
        verifier_sql(f"select 1 from {MART}; drop table {MART}", PROJET)


@pytest.mark.parametrize(
    "table",
    [
        f"`{PROJET}.raw.prix_carburants`",
        f"`{PROJET}.analytics.INFORMATION_SCHEMA.TABLES`",
        "`autre-projet.analytics.mart_stations_13`",
        "mart_stations_13",
    ],
)
def test_refuse_les_autres_tables(table):
    with pytest.raises(RequeteRefusee):
        verifier_sql(f"select * from {table}", PROJET)


def test_refuse_un_sql_illisible():
    with pytest.raises(RequeteRefusee):
        verifier_sql("selec * fro", PROJET)
