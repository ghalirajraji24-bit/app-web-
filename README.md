# MTD Industrial Intelligence V3

Prototype local pour la gestion de production et la planification prédictive.

## Installation (Mac / Linux)
Ouvrir ce dossier dans VS Code, puis Terminal > New Terminal.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Ouvrir http://127.0.0.1:8000 dans le navigateur. Ne pas utiliser Live Server : l'interface nécessite l'API Python. Si le port est occupé, utiliser `--port 8001` et ouvrir cette nouvelle adresse. Arrêt : Ctrl+C.

## Premier essai
- Ouvrir Planification IA, sélectionner Farine, garder le mode démonstration, lancer les simulations.
- Ajouter une production confirmée (par exemple 100 kg de sablés à J4) puis relancer.
- Modifier les délais de livraison ou le niveau de service. Comparer les résultats.
- Pour travailler sur des données réelles, désactiver le mode démonstration. Les stocks et recettes préchargés sont également fictifs : ne pas les utiliser en entreprise sans adaptation. Les valeurs de prix et délai initiales sont des exemples à remplacer.

## Fonctionnement
Le moteur utilise un bootstrap empirique pondéré par récence et jour de semaine sur jusqu'à 84 jours, une explosion des recettes (MRP), 1 500 trajectoires de consommation, et un délai fournisseur uniforme discret. Les productions confirmées forment un plancher de demande, et non une addition au forecast global. Les réceptions déjà commandées sont supposées arriver à la date déclarée. Il sélectionne une date et une quantité parmi des commandes uniques, selon la cible de risque et le coût estimé d'achat + frais fixes + stockage. Si aucune décision ne satisfait la cible, il minimise le risque parmi les candidats. La cible porte sur l'absence de stock négatif en fin de journée sur l'horizon, pas sur le maintien du stock de sécurité. Le stock de sécurité est un indicateur distinct. Les entrées sont supposées arriver avant la consommation de la journée. La prévision exclut le jour en cours ; J1 = demain. Les jours sans saisie depuis le début de l'historique sont assimilés à zéro. Les plans passés ne sont pas automatiquement rapprochés des mouvements réels ; les retirer ou replanifier manuellement. Les stocks et recettes sont locaux au navigateur et à son origine, pas transférés automatiquement depuis les anciennes versions ouvertes à une autre adresse.

## Limites
Pas de connexion cloud, d'authentification, de synchronisation, de modèle ML entraîné ou de commande fournisseur automatique. Paramètres de simulation communs dans l'interface (à ajuster par matière). Aucun résultat de simulation ne constitue une garantie. Le modèle doit être calibré et évalué sur des données fiables de l'entreprise. Les données d'exemple ne sont pas des données de DAR KENZA. En cas d'historique insuffisant, seules les productions confirmées alimentent le calcul de besoin ; le risque de demande inconnue n'est pas estimé. Le mode démonstration utilise un historique synthétique indépendant des opérations réelles. Les coûts et contraintes de péremption, de capacité et de commandes multiples ne sont pas optimisés ici. L'API n'est pas destinée à une exposition publique.

## Fichiers
- index.html : interface V2 conservée + planification V3
- main.py : API FastAPI
- engine.py : moteur probabiliste
- requirements.txt : dépendances
- test_engine.py : tests unitaires (`python -m unittest test_engine`)

## V4 — Achats prévisionnels
Nouvelle vue par défaut : paramètres fournisseurs par matière, analyse simultanée des horizons 7, 14 et 30 jours, dates d'achat et de réception, budget estimé hors stockage et export CSV. Les horizons sont indépendants. Les clés de stockage V3 sont conservées : ouvrir sur la même origine (127.0.0.1:8000) et le même profil navigateur. Les paramètres fournisseurs V4 sont sauvegardés séparément. Les stocks et recettes restent locaux.
