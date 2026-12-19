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

## 2. Déclarer les dépendances dans `pyproject.toml` de la plateforme

Ne pas toucher à `[project] dependencies` : ce sont les dépendances du front. Les nôtres vont dans `[dependency-groups]`, sur le modèle du pipeline 3 :

```toml
[dependency-groups]
pipeline2 = [
    "networkx>=3.5",
    "pandas>=2.3.3",
    "scipy>=1.16",
]
pipeline2-gnn = [
    { include-group = "pipeline2" },
    # torch 2.16 a retiré torch.jit.script, encore utilisé par torch_geometric 2.8
    "torch>=2.4,<2.16",
    "torch_geometric>=2.5",
]
```

Et ajouter `"pipeline2"` (pas `pipeline2-gnn`, pour ne pas imposer torch à tout le monde) à la liste `default-groups` de `[tool.uv]`, par exemple `default-groups = ["dev", "pipeline1", "pipeline2", "pipeline3"]`.

Si `pyproject.toml` est en conflit à la fusion avec la branche d'un autre pipeline, garder les groupes des deux côtés et réunir les deux listes `default-groups`.

## 3. Tester sur la plateforme

Depuis la racine du dépôt de la plateforme :

```bash
uv sync                                                             # groupes par défaut, sans torch
uv run pytest tests/pipeline2                                       # tests hors ligne, test GNN sauté
uv run src/load/pipeline2/load.py --month 2026-09 --no-gnn
uv sync --group pipeline2-gnn                                       # avec les GNN (torch, gros téléchargement)
uv run --group pipeline2-gnn pytest tests/pipeline2                 # tous les tests, GNN compris
uv run --group pipeline2-gnn src/load/pipeline2/load.py --month 2026-09
uv run streamlit run frontend/app.py                                # onglet pipeline-2 : les fichiers doivent être « trouvés »
```

En Python, les paramètres de `load()` se passent toujours par nom (bloc `in` puis bloc `params` du YAML) : `load(month="2026-09", gnn=False)`.

La première ligne affichée doit être `[pages] .../data/general/in/politic_related_pages.json + pages de départ de .../data/pipeline-2/in/seed_pages`.

## 4. Ne pas committer

- `data/pipeline-2/in/clickstream-frwiki-*.tsv.gz` : ≈ 50 Mo par mois, retéléchargé automatiquement ;
- les sorties de `data/pipeline-2/out/`, sauf si le groupe décide de les publier comme l'a fait le pipeline 3.

## 5. Règles du dépôt de la plateforme

- branche créée depuis `dev` à partir d'un work item : `feat/<numéro>-<nom>` ;
- commits : `feat: ...`, `fix: ...`, `docs: ...` ;
- email git : l'adresse `prenom.nom@epita.fr`.
