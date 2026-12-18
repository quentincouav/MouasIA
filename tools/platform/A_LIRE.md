# Livraison du pipeline 2 sur la plateforme Maouss_Promo_2027

Ce dossier est généré par `python tools/export_platform.py` depuis le dépôt du groupe. Ne pas le modifier à la main : corriger le dépôt du groupe, puis relancer l'export.

## 1. Copier dans le dépôt de la plateforme

Tout, sauf ce fichier `A_LIRE.md`, se copie à la racine du dépôt Maouss_Promo_2027, en gardant les chemins :

```text
schemes/pipeline-2.yaml                       remplace le YAML actuel (celui avec les TODO)
src/exec_load/pipeline2/                      le code du pipeline
src/load/pipeline2/load.py                    le point d'entrée load()
data/pipeline-2/in/seed_pages/                pages de départ du crawler (2 CSV)
tests/pipeline2/                              les tests
```

`data/general/in/politic_related_pages.json` est déjà sur la plateforme : ne pas y toucher.

## 2. Ajouter les dépendances dans `pyproject.toml` de la plateforme

Dans `[project] dependencies` :

```toml
    "pandas>=2.3.3",
    "networkx>=3.5",
    "scipy>=1.16",
```

Et dans `[project.optional-dependencies]`, comme `pipeline3-huggingface` :

```toml
pipeline2-gnn = ["torch>=2.4,<2.16", "torch_geometric>=2.5"]  # torch 2.16 a retiré torch.jit.script, encore utilisé par torch_geometric 2.8
```

## 3. Tester sur la plateforme

Depuis la racine du dépôt de la plateforme :

```bash
uv sync                                                  # sans les GNN
uv run pytest tests/pipeline2                            # tests hors ligne
uv run src/load/pipeline2/load.py --month 2026-09 --no-gnn
uv sync --extra pipeline2-gnn                            # avec les GNN (torch, gros téléchargement)
uv run src/load/pipeline2/load.py --month 2026-09
uv run streamlit run frontend/app.py                     # onglet pipeline-2 : les fichiers doivent être « trouvés »
```

La première ligne affichée doit être `[pages] .../data/general/in/politic_related_pages.json + pages de départ de .../data/pipeline-2/in/seed_pages`.

## 4. Ne pas committer

- `data/pipeline-2/in/clickstream-frwiki-*.tsv.gz` : ≈ 50 Mo par mois, retéléchargé automatiquement ;
- les sorties de `data/pipeline-2/out/`, sauf si le groupe décide de les publier comme l'a fait le pipeline 3.

## 5. Règles du dépôt de la plateforme

- branche créée depuis `dev` à partir d'un work item : `feat/<numéro>-<nom>` ;
- commits : `feat: ...`, `fix: ...`, `docs: ...` ;
- email git : l'adresse `prenom.nom@epita.fr`.
