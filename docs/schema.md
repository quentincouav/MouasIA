# Schéma : pipeline clickstream / GNN

La référence est [schemes/pipeline-2.yaml](../schemes/pipeline-2.yaml), le fichier lu par la plateforme commune. `tests/test_scheme.py` vérifie que le code fait ce qu'il déclare (chemins, colonnes, arguments de `load()`, signature de `load_graph`). Les chemins partent du dossier `data/` de la plateforme (`MAOUSS_DATA_DIR`, par défaut `data/` du dépôt).

## Lancement

`load()` de `script/load.py`, ou `python script/load.py --month AAAA-MM`. Ses arguments portent les noms des entrées puis des paramètres du YAML, dans cet ordre, et se passent toujours par nom : `load(*, clickstream, politic_related_pages, seed_pages, month, min_score, force, gnn)`, par exemple `load(month="2026-09")`. Sur la plateforme, ce fichier est `src/load/pipeline2/load.py` et le code est dans `src/exec_load/pipeline2/` ; le code détecte où il tourne et utilise dans les deux cas le `data/` à la racine du dépôt.

## Entrée

- Mois à analyser (`AAAA-MM`)
- Clickstream Wikipédia FR du mois : `data/pipeline-2/in/clickstream-frwiki-<mois>.tsv.gz`, téléchargé automatiquement, ou passé avec `--clickstream`
- Pages politiques trouvées par le crawler : fichier partagé `data/general/in/politic_related_pages.json`, au format `{"politic_related_pages": {"<titre ou URL>": <score>}}`. Un autre fichier peut être passé avec `--politic-related-pages <chemin>`. Si le fichier partagé est absent, le pipeline lit la copie du submodule `external/find_relevant_wiki_pages/`.
- Pages de départ du crawler : `data/pipeline-2/in/seed_pages/*.csv` (séparateur `;`, colonne `Url`), ajoutées avec un score de 1 car certaines manquent dans la liste partagée (ex. `Éric_Zemmour`). Un autre dossier peut être passé avec `--seed-pages <dossier>`. Si ce dossier est absent, le pipeline lit `external/find_relevant_wiki_pages/data/`.

## Data utilisable

- Transitions entre pages politiques : `data/pipeline-2/out/processed/<mois>/edges.csv.gz`, colonnes `prev,curr,type,n`
- Graphe de navigation : `data/pipeline-2/out/processed/<mois>/graph.json`, format node-link networkx, à charger avec `script/graph.py` :
  `load_graph(path: str) -> networkx.DiGraph`
  - `path` : chemin du graph.json
  - retour : graphe orienté ; nœuds = pages (attributs `theme`, `in_theme`, `pertinence`, `entrees_<source>`), arêtes `prev -> curr` (attributs `n` = nombre de clics, `type`)
- Résumé du mois : `data/pipeline-2/out/processed/<mois>/summary.json`
- Historique de tous les mois : `data/pipeline-2/out/processed/history.csv`, colonnes `month,page,theme,rang,pagerank,clics_entrants,entrees_externes,audience_estimee,pertinence`

## Sortie

- Pages similaires aux pages politiques, GCN : `data/pipeline-2/out/gold/<mois>/gnn_similar_pages.csv`, colonnes `month,page,similar_page,rank,cosine`
- Communautés de navigation, GCN + Louvain : `data/pipeline-2/out/gold/<mois>/gnn_communities.csv`, colonnes `month,page,community_id,community_size`
- Influence des pages, GAT : `data/pipeline-2/out/gold/<mois>/gnn_page_influence.csv`, colonnes `month,page,influence_score,outgoing_transitions,outgoing_clicks`
- Transitions importantes, GAT : `data/pipeline-2/out/gold/<mois>/gnn_transitions.csv`, colonnes `month,source,target,clicks,attention,importance`
- Qualité des modèles : `data/pipeline-2/out/gold/<mois>/gnn_summary.json`, au format `{"month": "AAAA-MM", "nodes": XX, "edges": XX, "gcn": {"val_auc": XX, "test_auc": XX, "epochs": XX}, "gat": {"final_loss": XX, "epochs": XX}, "communities": XX}`
