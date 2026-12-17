from datetime import date
from decimal import Decimal

from assistant.evaluation import chiffres_cites, memes_resultats, normaliser


def test_normalise_nombres_dates_et_textes():
    assert normaliser(Decimal("1.81234")) == 1.812
    assert normaliser(23) == 23.0
    assert normaliser(date(2026, 12, 17)) == "2026-12-17"
    assert normaliser("  Gazole ") == "gazole"


def test_accepte_des_colonnes_en_plus_chez_le_modele():
    reference = [{"prix": 1.812}]
    modele = [{"jour": date(2026, 12, 17), "adresse": "Chemin du Roy d'Espagne", "prix": 1.8124}]
    assert memes_resultats(reference, modele)


def test_ignore_l_ordre_des_lignes():
    reference = [{"p": 1.9}, {"p": 2.0}]
    modele = [{"p": 2.0}, {"p": 1.9}]
    assert memes_resultats(reference, modele)


def test_refuse_un_nombre_de_lignes_different():
    # Le piège des ex aequo : LIMIT 1 au lieu de toutes les stations au prix minimum
    reference = [{"prix": 1.812}] * 4
    modele = [{"prix": 1.812}]
    assert not memes_resultats(reference, modele)


def test_refuse_des_valeurs_differentes():
    assert not memes_resultats([{"prix": 1.812}], [{"prix": 1.813}])


def test_chiffres_cites_avec_virgule_ou_point():
    reference = [{"prix": 1.812, "n": 23}]
    assert chiffres_cites(reference, "1,812 € dans 23 stations")
    assert chiffres_cites(reference, "1.812 EUR, 23 stations")
    assert not chiffres_cites(reference, "environ 1,81 €, 23 stations")
