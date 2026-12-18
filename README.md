# Observatoire Wikipédia France 2027 : signal de navigation

Notre groupe étudie **comment les lecteurs naviguent entre les pages politiques de Wikipédia FR**.

À partir du clickstream publié chaque mois par Wikimedia (« X lecteurs sont passés de la page A à la page B »), on :
1. garde les pages liées à la politique française ;
2. construit un graphe de navigation (une page = un nœud, des clics = une arête) ;
3. applique des GNN dessus pour trouver des pages proches, des communautés et les pages qui orientent le plus les lecteurs.

Le format des fichiers produits est décrit dans [docs/schema.md](docs/schema.md).

## Installation

```bash
git clone --recurse-submodules git@github.com:quentincouav/MouasIA.git
cd MouasIA
python3 -m venv .venv
source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # version CPU, plus légère
pip install -r requirements-dev.txt
```

Si le dépôt est déjà cloné sans `--recurse-submodules` :

```bash
git submodule update --init
```

> Sans le submodule, le pipeline tourne quand même, sans aucune erreur, mais il filtre avec les mots-clés seulement : le graphe est environ 5 fois plus petit (≈ 8 000 pages au lieu de ≈ 40 000). Vérifier qu'au lancement il n'y a pas le message.

## Utilisation

Les fichiers suivent l'arborescence de la plateforme commune, décrite dans [schemes/pipeline-2.yaml](schemes/pipeline-2.yaml) :

```text
data/
├── general/in/politic_related_pages.json   # liste partagée des pages politiques
└── pipeline-2/
    ├── in/                                 # dumps clickstream
    └── out/
        ├── processed/<mois>/               # graphe du mois
        └── gold/<mois>/                    # résultats GNN
```

Tout d'un coup (graphe puis GNN), comme sur la plateforme :

```bash
python script/load.py --month 2026-09
python script/load.py --month 2026-09 --politic-related-pages chemin/politic_related_pages.json
python script/load.py --month 2026-09 --no-gnn      # sans torch
```

Ou étape par étape :

### 1. Construire le graphe d'un mois

```bash
python script/pipeline.py --month 2026-09
```

- télécharge le clickstream du mois dans `data/pipeline-2/in/` (une seule fois, ≈ 50 Mo) ;
- écrit le graphe et les indicateurs dans `data/pipeline-2/out/processed/2026-09/`.

Autres options :

```bash
python script/pipeline.py                            # dernier mois publié par Wikimedia
python script/pipeline.py --from 2026-09 --to 2026-11  # plusieurs mois d'un coup
python script/pipeline.py --month 2026-09 --force    # refaire un mois déjà traité
python script/pipeline.py --month 2026-09 --politic-related-pages chemin/politic_related_pages.json  # autre liste que data/general/in/
```

### 2. Lancer les GNN

```bash
python script/gnn.py --month 2026-09
```

Durée : environ 1 min 30 sur CPU. Les résultats arrivent dans `data/pipeline-2/out/gold/2026-09/` :

| fichier | contenu |
|---|---|
| `gnn_similar_pages.csv` | les 5 pages les plus proches de chaque page politique (GCN) |
| `gnn_communities.csv` | communautés de pages lues ensemble (GCN + Louvain) |
| `gnn_page_influence.csv` | pages qui orientent le plus les lecteurs vers d'autres pages (GAT) |
| `gnn_transitions.csv` | importance de chaque transition A → B (GAT) |
| `gnn_summary.json` | qualité des modèles (AUC du GCN, loss du GAT) |

### 3. Lancer l'API

```bash
python script/main.py
```

Puis ouvrir <http://127.0.0.1:8000/docs> pour la documentation interactive.

| route | rôle |
|---|---|
| `GET /months` | mois disponibles |
| `GET /themes` | thèmes et mots-clés utilisés |
| `GET /summary?month=2026-09` | résumé d'un mois (taille du graphe, top 10 PageRank) |
| `GET /data/{n}` | les n transitions les plus cliquées |
| `GET /graph?min_clics=50` | graphe au format node-link (filtré pour rester affichable) |
| `POST /update?month=2026-10` | lance le pipeline en arrière-plan |
| `GET /update/jobs` | état des mises à jour en cours |

L'API vérifie toutes les 12 h si un nouveau mois est publié, et le traite automatiquement.

### 4. Tests

```bash
python -m pytest
```

`tests/test_scheme.py` vérifie que [schemes/pipeline-2.yaml](schemes/pipeline-2.yaml) décrit bien ce que fait le code. Après un changement de chemin, de colonne ou d'argument, mettre le YAML à jour.

## Livrer sur la plateforme commune

```bash
python tools/export_platform.py
```

Cette commande prépare `platform_export/` (ignoré par git) avec tout ce qu'il faut copier dans le dépôt Maouss_Promo_2027 : `schemes/`, `src/exec_load/pipeline2/`, `src/load/pipeline2/`, `data/pipeline-2/in/seed_pages/` et `tests/pipeline2/`. Les étapes sont dans `platform_export/A_LIRE.md`. Le code n'est pas réécrit pour la plateforme : il détecte s'il tourne dans `src/exec_load/pipeline2/` ou dans `script/`.

