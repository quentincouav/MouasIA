"""
GNN sur le graphe de navigation d'un mois (code repris de GNN_code.ipynb).

- GCN : un embedding par page -> pages similaires + communautés de navigation
- GAT : attention sur les transitions -> influence des pages + transitions importantes

Lit   data/pipeline-2/out/processed/<mois>/graph.json   (produit par pipeline.py)
Écrit data/pipeline-2/out/gold/<mois>/gnn_*.csv + gnn_summary.json   (format : schemes/pipeline-2.yaml)

Usage :
    python script/gnn.py --month 2026-09
    python script/gnn.py                  # dernier mois traité par pipeline.py

Limites :
- les scores décrivent ce que le modèle apprend de la navigation, ce n'est pas une causalité ;
- les id de communauté changent d'un mois à l'autre, on ne peut pas les comparer directement.
"""
import argparse
import json
import math
import os

import networkx as nx
import pandas as pd
import torch
import torch.nn.functional as F
from torch_geometric.nn import GATv2Conv, GCNConv
from torch_geometric.utils import negative_sampling

from extrate import GOLD_DIR
from graph import load_graph
from pipeline import PROCESSED_DIR, month_dir

GCN_EPOCHS = 500
GAT_EPOCHS = 100
NB_SIMILAR = 5  # nombre de pages similaires gardées par page
AUC_SAMPLE = 2000  # nombre max de liens comparés pour calculer l'AUC


# ---------------------------------------------------------------- modèles

class GCNEncoder(torch.nn.Module):
    """Encode les pages à partir de leurs attributs et de leurs voisins."""

    def __init__(self, dim_in, dim_hidden, dim_out):
        super().__init__()
        self.conv1 = GCNConv(dim_in, dim_hidden)
        self.conv2 = GCNConv(dim_hidden, dim_out)

    def forward(self, x, edge_index, edge_weight=None):
        x = self.conv1(x, edge_index, edge_weight=edge_weight)
        x = F.relu(x)
        x = F.dropout(x, p=0.3, training=self.training)
        return self.conv2(x, edge_index, edge_weight=edge_weight)


class GATLinkPredictor(torch.nn.Module):
    """Prédit si une transition source -> cible existe, en apprenant une attention par arête."""

    def __init__(self, dim_in, dim_hidden=16, dim_out=32, heads=4):
        super().__init__()
        self.gat1 = GATv2Conv(dim_in, dim_hidden, heads=heads, concat=True,
                              dropout=0.3, edge_dim=1)
        self.gat2 = GATv2Conv(dim_hidden * heads, dim_out, heads=heads, concat=False,
                              dropout=0.3, edge_dim=1)
        self.source_projection = torch.nn.Linear(dim_out, dim_out, bias=False)

    def forward(self, x, edge_index, edge_attr, return_attention_weights=False):
        x = F.dropout(x, p=0.3, training=self.training)
        x = F.elu(self.gat1(x, edge_index, edge_attr=edge_attr))
        x = F.dropout(x, p=0.3, training=self.training)
        if return_attention_weights:
            return self.gat2(x, edge_index, edge_attr=edge_attr, return_attention_weights=True)
        return self.gat2(x, edge_index, edge_attr=edge_attr)

    def score_edges(self, embeddings, edge_index):
        source = self.source_projection(embeddings[edge_index[0]])
        target = embeddings[edge_index[1]]
        return (source * target).sum(dim=1)


# ---------------------------------------------------------------- outils

def make_undirected(G):
    """Graphe non orienté : les clics A -> B et B -> A sont additionnés dans 'weight'."""
    graph = nx.Graph()
    graph.add_nodes_from(G.nodes(data=True))
    for source, target, attrs in G.edges(data=True):
        if source == target:
            continue
        clicks = float(attrs.get("n", 1))
        if graph.has_edge(source, target):
            graph[source][target]["weight"] += clicks
        else:
            graph.add_edge(source, target, weight=clicks)
    return graph


def dot_score(embeddings, pairs):
    return (embeddings[pairs[0]] * embeddings[pairs[1]]).sum(dim=1)


def link_auc(positive_scores, negative_scores, sample=AUC_SAMPLE):
    """
    Proba qu'un vrai lien ait un meilleur score qu'un faux (0.5 = hasard, 1 = parfait).
    On compare au plus `sample` vrais liens à `sample` faux liens tirés au hasard
    parce que sur un gros graphe il y aurait trop de comparaisons a faire.
    """
    generator = torch.Generator().manual_seed(1)
    pos = positive_scores[torch.randperm(len(positive_scores), generator=generator)[:sample]]
    neg = negative_scores[torch.randperm(len(negative_scores), generator=generator)[:sample]]
    comparisons = pos[:, None] - neg[None, :]
    return ((comparisons > 0).float().mean() +
            0.5 * (comparisons == 0).float().mean()).item()


# ---------------------------------------------------------------- GCN

def train_gcn(nav_graph, node_ids, node_index, epochs=GCN_EPOCHS, verbose=True):
    """
    Entraîne le GCN à retrouver les liens du graphe (80 % train, 10 % val, 10 % test).
    Renvoie (x, embeddings normalisés, auc validation, auc test).
    x = attributs des pages, réutilisés par le GAT.
    """
    pairs = list(nav_graph.edges(data=True))
    edge_index = torch.tensor([(node_index[s], node_index[t]) for s, t, _ in pairs],
                              dtype=torch.long).t().contiguous()
    both_directions = torch.cat((edge_index, edge_index.flip(0)), dim=1)
    edge_weight = torch.tensor([math.log1p(a["weight"]) for _, _, a in pairs], dtype=torch.float)

    # découpage des arêtes
    perm = torch.randperm(len(pairs), generator=torch.Generator().manual_seed(1))
    n_val = max(1, int(0.1 * len(pairs)))
    n_test = max(1, int(0.1 * len(pairs)))
    train_ids = perm[:len(pairs) - n_val - n_test]
    val_ids = perm[len(pairs) - n_val - n_test:len(pairs) - n_test]
    test_ids = perm[len(pairs) - n_test:]
    train_pairs = edge_index[:, train_ids]
    val_pairs = edge_index[:, val_ids]
    test_pairs = edge_index[:, test_ids]
    train_edge_index = torch.cat((train_pairs, train_pairs.flip(0)), dim=1)
    train_edge_weight = torch.cat((edge_weight[train_ids], edge_weight[train_ids]))

    # attributs des pages calculés sur le graphe d'entrainement seulement
    train_graph = nx.Graph()
    train_graph.add_nodes_from(node_ids)
    for i in train_ids.tolist():
        s, t, a = pairs[i]
        train_graph.add_edge(s, t, weight=a["weight"])
    pagerank = nx.pagerank(train_graph, weight="weight")
    features = [[math.log1p(train_graph.degree(n)),
                 math.log1p(train_graph.degree(n, weight="weight")),
                 pagerank[n]] for n in node_ids]
    x = torch.tensor(features, dtype=torch.float)
    x = (x - x.mean(dim=0)) / x.std(dim=0, unbiased=False).clamp_min(1e-8)

    # faux liens pour l'apprentissage et l'évaluation
    neg_train = negative_sampling(both_directions, num_nodes=len(node_ids),
                                  num_neg_samples=train_pairs.size(1))
    neg_val = negative_sampling(both_directions, num_nodes=len(node_ids),
                                num_neg_samples=val_pairs.size(1))
    neg_test = negative_sampling(both_directions, num_nodes=len(node_ids),
                                 num_neg_samples=test_pairs.size(1))

    model = GCNEncoder(dim_in=x.size(1), dim_hidden=32, dim_out=32)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=1e-4)
    targets = torch.cat((torch.ones(train_pairs.size(1)), torch.zeros(neg_train.size(1))))
    for epoch in range(epochs):
        model.train()
        optimizer.zero_grad()
        emb = model(x, train_edge_index, train_edge_weight)
        logits = torch.cat((dot_score(emb, train_pairs), dot_score(emb, neg_train)))
        loss = F.binary_cross_entropy_with_logits(logits, targets)
        loss.backward()
        optimizer.step()
        if verbose and epoch % 100 == 0:
            print(f"[gcn] epoch {epoch:>3} | loss {loss.item():.4f}")

    model.eval()
    with torch.no_grad():
        emb = model(x, train_edge_index, train_edge_weight)
        val_auc = link_auc(dot_score(emb, val_pairs), dot_score(emb, neg_val))
        test_auc = link_auc(dot_score(emb, test_pairs), dot_score(emb, neg_test))
    if verbose:
        print(f"[gcn] AUC validation {val_auc:.3f} | AUC test {test_auc:.3f}")

    embeddings = F.normalize(emb, p=2, dim=1)
    return x, embeddings, val_auc, test_auc


def similar_pages(embeddings, node_ids, node_index, pages, k=NB_SIMILAR):
    """
    Pour chaque page de `pages`, les k pages dont l'embedding est le plus proche (cosinus).
    Les pages similaires peuvent être n'importe quelle page du graphe.
    """
    k = min(k, len(node_ids) - 1)
    rows = []
    for page in pages:
        i = node_index[page]
        sims = embeddings @ embeddings[i]
        sims[i] = -float("inf")  # on ne se compare pas à soi-même
        top = torch.topk(sims, k=k)
        for rank, (j, score) in enumerate(zip(top.indices.tolist(), top.values.tolist()), start=1):
            rows.append({"page": page, "similar_page": node_ids[j],
                         "rank": rank, "cosine": round(score, 4)})
    return pd.DataFrame(rows, columns=["page", "similar_page", "rank", "cosine"])


def find_communities(nav_graph, embeddings, node_index):
    """
    Louvain sur un graphe où le poids d'une arête = log(1 + clics) x proximité GCN.
    Deux pages très cliquées entre elles ET proches pour le GCN finissent ensemble.
    """
    graph = nx.Graph()
    graph.add_nodes_from(nav_graph.nodes)
    for s, t, a in nav_graph.edges(data=True):
        affinity = float(torch.dot(embeddings[node_index[s]], embeddings[node_index[t]]))
        graph.add_edge(s, t, weight=math.log1p(a["weight"]) * (affinity + 1) / 2)

    communities = nx.community.louvain_communities(graph, weight="weight", seed=42)
    rows = []
    for community_id, members in enumerate(communities):
        for page in members:
            rows.append({"page": page, "community_id": community_id,
                         "community_size": len(members)})
    return pd.DataFrame(rows, columns=["page", "community_id", "community_size"])


# ---------------------------------------------------------------- GAT

def train_gat(G, x, node_index, epochs=GAT_EPOCHS, verbose=True):
    """
    Entraîne le GAT sur les transitions orientées.
    Renvoie (liste des transitions, {(source, cible): attention}, loss finale).
    """
    edges = [(s, t, a) for s, t, a in G.edges(data=True) if s != t]
    edge_index = torch.tensor([(node_index[s], node_index[t]) for s, t, _ in edges],
                              dtype=torch.long).t().contiguous()
    edge_attr = torch.tensor([math.log1p(float(a.get("n", 1))) for _, _, a in edges],
                             dtype=torch.float).unsqueeze(1)
    negative = negative_sampling(edge_index, num_nodes=x.size(0),
                                 num_neg_samples=edge_index.size(1))

    model = GATLinkPredictor(dim_in=x.size(1))
    optimizer = torch.optim.Adam(model.parameters(), lr=0.005, weight_decay=1e-4)
    targets = torch.cat((torch.ones(edge_index.size(1)), torch.zeros(negative.size(1))))
    for epoch in range(1, epochs + 1):
        model.train()
        optimizer.zero_grad()
        emb = model(x, edge_index, edge_attr)
        logits = torch.cat((model.score_edges(emb, edge_index),
                            model.score_edges(emb, negative)))
        loss = F.binary_cross_entropy_with_logits(logits, targets)
        loss.backward()
        optimizer.step()
        if verbose and epoch % 20 == 0:
            print(f"[gat] epoch {epoch:>3} | loss {loss.item():.4f}")

    model.eval()
    with torch.no_grad():
        _, (att_index, att_weights) = model(x, edge_index, edge_attr,
                                            return_attention_weights=True)
    # moyenne des têtes d'attention ; le GAT ajoute des boucles (s, s) qu'on ignore
    mean_att = att_weights.mean(dim=1)
    attention = {}
    for (s, t), score in zip(att_index.t().tolist(), mean_att.tolist()):
        if s != t:
            attention[(s, t)] = score
    return edges, attention, loss.item()


def influence_tables(G, edges, attention, node_index):
    """
    importance d'une transition = attention x log(1 + clics)
    influence d'une page = somme des importances de ses transitions sortantes
    """
    influence = {page: 0.0 for page in G.nodes}
    transitions = []
    for s, t, a in edges:
        clicks = int(a.get("n", 1))
        att = attention[(node_index[s], node_index[t])]
        importance = att * math.log1p(clicks)
        influence[s] += importance
        transitions.append({"source": s, "target": t, "clicks": clicks,
                            "attention": round(att, 4), "importance": round(importance, 4)})

    pages = []
    for page, score in influence.items():
        pages.append({"page": page, "influence_score": round(score, 4),
                      "outgoing_transitions": G.out_degree(page),
                      "outgoing_clicks": G.out_degree(page, weight="n")})

    df_pages = pd.DataFrame(pages).sort_values("influence_score", ascending=False)
    df_transitions = pd.DataFrame(transitions).sort_values("importance", ascending=False)
    return df_pages, df_transitions


# ---------------------------------------------------------------- lancement

def save_csv(df, month, path):
    df.insert(0, "month", month)
    df.to_csv(path, index=False)


def run_gnn(month, verbose=True):
    graph_path = os.path.join(month_dir(month), "graph.json")
    if not os.path.exists(graph_path):
        raise FileNotFoundError(f"{graph_path} introuvable : lancer d'abord "
                                f"`python script/pipeline.py --month {month}`")

    torch.manual_seed(1)
    G = load_graph(graph_path)
    if verbose:
        print(f"[gnn] {month} : {G.number_of_nodes():,} pages, {G.number_of_edges():,} transitions")

    nav_graph = make_undirected(G)
    node_ids = list(nav_graph.nodes)
    node_index = {page: i for i, page in enumerate(node_ids)}

    x, embeddings, val_auc, test_auc = train_gcn(nav_graph, node_ids, node_index, verbose=verbose)
    # pages similaires seulement pour les pages politiques (pas pour leurs voisins hors thème)
    political_pages = [page for page, d in G.nodes(data=True) if d.get("in_theme")]
    df_similar = similar_pages(embeddings, node_ids, node_index, political_pages)
    df_communities = find_communities(nav_graph, embeddings, node_index)

    edges, attention, gat_loss = train_gat(G, x, node_index, verbose=verbose)
    df_influence, df_transitions = influence_tables(G, edges, attention, node_index)

    out = os.path.join(GOLD_DIR, month)
    os.makedirs(out, exist_ok=True)
    save_csv(df_similar, month, os.path.join(out, "gnn_similar_pages.csv"))
    save_csv(df_communities, month, os.path.join(out, "gnn_communities.csv"))
    save_csv(df_influence, month, os.path.join(out, "gnn_page_influence.csv"))
    save_csv(df_transitions, month, os.path.join(out, "gnn_transitions.csv"))

    summary = {
        "month": month,
        "nodes": G.number_of_nodes(),
        "edges": G.number_of_edges(),
        "gcn": {"val_auc": round(val_auc, 4), "test_auc": round(test_auc, 4),
                "epochs": GCN_EPOCHS},
        "gat": {"final_loss": round(gat_loss, 4), "epochs": GAT_EPOCHS},
        "communities": int(df_communities["community_id"].nunique()),
    }
    with open(os.path.join(out, "gnn_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"[gnn] {month} terminé -> {out}")
    return summary


def latest_processed_month():
    """Dernier mois traité par pipeline.py (écrit dans data/pipeline-2/out/processed/latest.txt)."""
    path = os.path.join(PROCESSED_DIR, "latest.txt")
    if not os.path.exists(path):
        raise FileNotFoundError("Aucun mois traité : lancer d'abord `python script/pipeline.py`")
    with open(path) as f:
        return f.read().strip()


def main():
    p = argparse.ArgumentParser(description="GNN (GCN + GAT) sur le graphe de navigation d'un mois")
    p.add_argument("--month", help="mois AAAA-MM (défaut : dernier mois traité)")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args()

    month = args.month or latest_processed_month()
    run_gnn(month, verbose=not args.quiet)


if __name__ == "__main__":
    main()
