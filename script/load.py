"""
Pipeline 2 : graphe de navigation entre pages politiques (clickstream Wikipédia FR) + GNN.
Point d'entrée décrit par schemes/pipeline-2.yaml : les arguments de load() portent
les noms des entrées `in` et des `params` du YAML.

Le même fichier sert à deux endroits :
    plateforme commune : src/load/pipeline2/load.py  (code dans src/exec_load/pipeline2/)
    dépôt du groupe    : script/load.py              (code dans script/)

Usage, depuis la racine du dépôt :
    uv run src/load/pipeline2/load.py --month 2026-09 --no-gnn     (plateforme, sans GNN)
    uv run --group pipeline2-gnn src/load/pipeline2/load.py --month 2026-09   (avec GNN)
    python script/load.py --month 2026-09                          (dépôt du groupe)
    ... --month 2026-09 --politic-related-pages chemin/politic_related_pages.json
    ... --month 2026-09 --clickstream chemin/clickstream-frwiki-2026-09.tsv.gz --no-gnn

En Python (importer ce module ne lance rien) :
    import sys; sys.path.insert(0, "src/load/pipeline2")
    from load import load, load_graph
    load(month="2026-09")            # paramètres toujours nommés
"""
import argparse
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.normpath(_HERE).split(os.sep)[-3:] == ["src", "load", "pipeline2"]:
    _CODE_DIR = os.path.join(os.path.dirname(os.path.dirname(_HERE)), "exec_load", "pipeline2")
else:
    _CODE_DIR = _HERE
if _CODE_DIR not in sys.path:
    sys.path.insert(0, _CODE_DIR)

from extrate import GOLD_DIR, PROCESSED_DIR, latest_available_month  # noqa: E402
from graph import load_graph  # noqa: E402
from pipeline import run_month  # noqa: E402
from relevant_pages import DEFAULT_MIN_SCORE  # noqa: E402

__all__ = ["GOLD_DIR", "PROCESSED_DIR", "load", "load_graph"]


def load(*,
         # bloc `in` du YAML
         clickstream: str | None = None,
         politic_related_pages: str | None = None,
         seed_pages: str | None = None,
         # bloc `params` du YAML
         month: str | None = None,
         min_score: float = DEFAULT_MIN_SCORE,
         force: bool = False,
         gnn: bool = True) -> dict:
    """
    Construit le graphe de navigation d'un mois puis lance les GNN.

    month : AAAA-MM (défaut : dernier mois publié par Wikimedia).
    clickstream : dump local du mois ; None = téléchargé dans data/pipeline-2/in/.
    politic_related_pages : liste JSON des pages politiques ; None = fichier partagé
        data/general/in/politic_related_pages.json.
    seed_pages : dossier des pages de départ du crawler (CSV) ; None =
        data/pipeline-2/in/seed_pages/.
    min_score : score minimal des pages de politic_related_pages.
    force : refaire un mois déjà traité.
    gnn : lancer aussi les GNN (demande torch et torch_geometric).

    Retour : {"pipeline": contenu de summary.json, "gnn": contenu de gnn_summary.json
    ou None si gnn=False}. Lève FileNotFoundError si un fichier donné n'existe pas.
    """
    month = month or latest_available_month()
    summary = run_month(month, local_file=clickstream, force=force, min_score=min_score,
                        pages_file=politic_related_pages, seed_dir=seed_pages)
    gnn_summary = None
    if gnn:
        gnn_file = os.path.join(GOLD_DIR, month, "gnn_summary.json")
        if os.path.exists(gnn_file) and not force:
            with open(gnn_file, encoding="utf-8") as f:
                gnn_summary = json.load(f)
        else:
            from gnn import run_gnn  # import tardif : torch est lourd
            gnn_summary = run_gnn(month)
    return {"pipeline": summary, "gnn": gnn_summary}


def main():
    p = argparse.ArgumentParser(description="Pipeline 2 : graphe de navigation + GNN")
    p.add_argument("--month", help="mois AAAA-MM (défaut : dernier disponible)")
    p.add_argument("--clickstream", help="dump clickstream local (.tsv ou .tsv.gz)")
    p.add_argument("--politic-related-pages", dest="politic_related_pages",
                   help="liste JSON des pages politiques (défaut : fichier partagé)")
    p.add_argument("--seed-pages", dest="seed_pages",
                   help="dossier des pages de départ du crawler (défaut : data/pipeline-2/in/seed_pages/)")
    p.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE,
                   help="score minimal des pages politiques (défaut : %(default)s)")
    p.add_argument("--force", action="store_true", help="refaire un mois déjà traité")
    p.add_argument("--no-gnn", action="store_true", help="ne pas lancer les GNN")
    args = p.parse_args()
    if args.clickstream and not args.month:
        p.error("--clickstream nécessite --month")
    load(clickstream=args.clickstream, politic_related_pages=args.politic_related_pages,
         seed_pages=args.seed_pages, month=args.month, min_score=args.min_score,
         force=args.force, gnn=not args.no_gnn)


if __name__ == "__main__":
    main()
