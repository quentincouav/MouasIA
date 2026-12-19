# Pipeline 2 : graphe de navigation (clickstream) + GNN

Construit, pour un mois donné, le graphe de navigation des lecteurs de Wikipédia FR entre pages politiques, à partir du clickstream publié par Wikimedia (« X lecteurs sont passés de la page A à la page B »). Applique ensuite des GNN dessus : pages similaires et communautés (GCN + Louvain), pages qui orientent le plus les lecteurs et transitions importantes (GAT).

Description complète des entrées et sorties : `schemes/pipeline-2.yaml`.
Dépôt du groupe : <https://github.com/quentincouav/MouasIA>.

## Prérequis

- groupe uv `pipeline2` (`pandas`, `networkx`, `scipy`) pour le graphe, installé par défaut ;
- groupe uv `pipeline2-gnn` (en plus : `torch`, `torch_geometric`) pour les GNN : `uv sync --group pipeline2-gnn`. Sans lui, lancer avec `--no-gnn` (en Python, `gnn=False`) ;
- un accès réseau à dumps.wikimedia.org, si le dump du mois n'est pas déjà dans `data/pipeline-2/in/` (≈ 50 Mo par mois).

## Fichiers

| chemin | rôle |
|---|---|
| `src/load/pipeline2/load.py` | `load(...)` : lance le pipeline (et CLI) ; réexporte `load_graph` |
| `src/exec_load/pipeline2/` | le code du pipeline : `extrate.py` (téléchargement, lecture), `relevant_pages.py` (périmètre), `graph.py` (graphe, `load_graph`), `pipeline.py` (un mois), `gnn.py` (GCN, GAT) |
| `data/general/in/politic_related_pages.json` | liste des pages politiques (entrée commune) |
| `data/pipeline-2/in/seed_pages/` | pages de départ du crawler, dont certaines manquent dans la liste commune |
| `data/pipeline-2/in/` | dumps clickstream, téléchargés automatiquement |
| `data/pipeline-2/out/processed/` | graphe de chaque mois, historique |
| `data/pipeline-2/out/gold/` | résultats GNN de chaque mois |
| `tests/pipeline2/` | tests hors ligne (le test GNN est sauté sans `torch_geometric`) |

## Lancer, depuis la racine du dépôt

```bash
uv run --group pipeline2-gnn src/load/pipeline2/load.py --month 2026-09   # graphe + GNN
uv run src/load/pipeline2/load.py --month 2026-09 --no-gnn                # graphe seul
uv run src/load/pipeline2/load.py --no-gnn                                # dernier mois publié par Wikimedia
uv run src/load/pipeline2/load.py --month 2026-09 --no-gnn --force        # refaire un mois déjà traité
uv run --group pipeline2-gnn pytest tests/pipeline2                       # tests hors ligne (GNN compris)
```

En Python, importer `load` ne lance rien :

```python
import sys
sys.path.insert(0, "src/load/pipeline2")
from load import PROCESSED_DIR, load, load_graph

load(month="2026-09", gnn=False)
G = load_graph(f"{PROCESSED_DIR}/2026-09/graph.json")
```

`load(*, clickstream, politic_related_pages, seed_pages, month, min_score, force, gnn)` : les entrées (bloc `in` du YAML) puis les paramètres (bloc `params`), toujours passés par nom. Les fichiers d'entrée ont pour défaut ceux de `data/` ci-dessus. Un mois déjà traité n'est pas recalculé, sauf avec `force=True`.

Le code cherche `data/` à la racine du dépôt. La variable d'environnement `MAOUSS_DATA_DIR` permet d'en utiliser un autre.
