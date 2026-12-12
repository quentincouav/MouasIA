# Schéma : pipeline clickstream / GNN

## Entrée
- Mois à analyser (`AAAA-MM`)
- Clickstream Wikipédia FR du mois (data/raw/clickstream-frwiki-<mois>.tsv.gz, téléchargé automatiquement)
- Pages politiques trouvées par le crawler (external/find_relevant_wiki_pages/politic_related_pages.json)

## Data utilisable
- Transitions entre pages politiques (data/processed/<mois>/edges.csv.gz avec les colonnes : prev,curr,type,n)
- Graphe de navigation (data/processed/<mois>/graph.json, format node-link networkx, à charger avec `load_graph`)
- Historique de tous les mois (data/processed/history.csv avec les colonnes : month,page,theme,rang,pagerank,clics_entrants,entrees_externes,audience_estimee,pertinence)

## Sortie
- Pages similaires aux pages politiques, GCN (data/gold/<mois>/gnn_similar_pages.csv avec les colonnes : month,page,similar_page,rank,cosine)
- Communautés de navigation, GCN + Louvain (data/gold/<mois>/gnn_communities.csv avec les colonnes : month,page,community_id,community_size)
- Influence des pages, GAT (data/gold/<mois>/gnn_page_influence.csv avec les colonnes : month,page,influence_score,outgoing_transitions,outgoing_clicks)
- Transitions importantes, GAT (data/gold/<mois>/gnn_transitions.csv avec les colonnes : month,source,target,clicks,attention,importance)
- Qualité des modèles (data/gold/<mois>/gnn_summary.json au format {"month": "AAAA-MM", "gcn": {"val_auc": XX, "test_auc": XX}, "gat": {"final_loss": XX}, "communities": XX})
