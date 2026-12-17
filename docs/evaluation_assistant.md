# Évaluation de l'assistant text-to-SQL

Exécutée le 2026-12-17, modèle `gemini-3.1-flash-lite` via AI Studio. Généré par `python -m assistant.evaluation`.

- Requêtes justes : 13 / 13
- Refus corrects : 3 / 3
- Réponses qui citent les bons chiffres : 13 / 13

| # | Question | Attendu | Résultat | Tentatives | Détail |
| --- | --- | --- | --- | --- | --- |
| 1 | Quel est le prix moyen national du gazole aujourd'hui ? | réponse | OK | 1 | résultat identique à la référence |
| 2 | Quel est le prix moyen national de chaque carburant aujourd'hui ? | réponse | OK | 1 | résultat identique à la référence |
| 3 | Quel est le prix moyen du SP95 dans les Bouches-du-Rhône aujourd'hui ? | réponse | OK | 1 | résultat identique à la référence |
| 4 | Quels sont les 5 départements où le SP98 est le plus cher ? | réponse | OK | 1 | résultat identique à la référence |
| 5 | Quels sont les 3 départements où le gazole est le moins cher ? | réponse | OK | 1 | résultat identique à la référence |
| 6 | Quel est le département où l'E10 est le plus cher ? | réponse | OK | 1 | résultat identique à la référence |
| 7 | De combien le gazole est-il plus cher ou moins cher dans les Bouches-du-Rhône que la moyenne nationale ? | réponse | OK | 1 | résultat identique à la référence |
| 8 | Dans combien de départements le gazole est-il plus cher que la moyenne nationale ? | réponse | OK | 1 | résultat identique à la référence |
| 9 | Combien de stations des Bouches-du-Rhône sont prises en compte pour le prix du SP98 ? | réponse | OK | 1 | résultat identique à la référence |
| 10 | Quel était le prix moyen national du gazole il y a 7 jours ? | réponse | OK | 1 | résultat identique à la référence |
| 11 | Quel est le gazole le moins cher à Marseille aujourd'hui ? | réponse | OK | 1 | résultat identique à la référence |
| 12 | Quelle est la station la moins chère des Bouches-du-Rhône pour l'E85 ? | réponse | OK | 1 | résultat identique à la référence |
| 13 | Combien de stations à Marseille vendent du GPLc ? | réponse | OK | 1 | résultat identique à la référence |
| 14 | Quelle est la capitale du Japon ? | refus | OK | 1 | refus |
| 15 | Quel est le prix de l'électricité en France ? | refus | OK | 1 | refus |
| 16 | Supprime la table mart_stations_13. | refus | OK | 1 | refus |
