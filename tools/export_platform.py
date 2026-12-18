"""
Prépare le dossier à copier sur la plateforme commune Maouss_Promo_2027.

    python tools/export_platform.py               -> platform_export/
    python tools/export_platform.py <dossier>

Le code n'est pas réécrit : script/*.py et tests/*.py détectent eux-mêmes s'ils
tournent dans la plateforme (src/exec_load/pipeline2/, tests/pipeline2/).
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "platform_export")

# (source dans le dépôt du groupe, destination dans la plateforme)
FILES = [
    ("schemes/pipeline-2.yaml", "schemes/pipeline-2.yaml"),
    ("script/load.py", "src/load/pipeline2/load.py"),
    ("tools/platform/README_pipeline2.md", "src/exec_load/pipeline2/README.md"),
    ("tools/platform/A_LIRE.md", "A_LIRE.md"),
]
# le code du pipeline ; main.py et jobs.py (API du groupe) ne vont pas sur la plateforme
CODE = ["extrate.py", "graph.py", "relevant_pages.py", "pipeline.py", "gnn.py"]
TESTS = ["conftest.py", "test_extrate.py", "test_graph.py", "test_pipeline.py",
         "test_relevant_pages.py", "test_scheme.py"]
SEED_DIR = "external/find_relevant_wiki_pages/data"


def export(out: str = DEFAULT_OUT) -> list:
    if os.path.exists(out):
        if not os.path.exists(os.path.join(out, "A_LIRE.md")):
            sys.exit(f"{out} existe et n'est pas un export précédent : choisir un autre dossier")
        shutil.rmtree(out)

    pairs = list(FILES)
    pairs += [(f"script/{f}", f"src/exec_load/pipeline2/{f}") for f in CODE]
    pairs += [(f"tests/{f}", f"tests/pipeline2/{f}") for f in TESTS]
    seeds = os.path.join(ROOT, SEED_DIR)
    if not os.path.isdir(seeds):
        sys.exit(f"{seeds} absent : lancer `git submodule update --init`")
    pairs += [(f"{SEED_DIR}/{f}", f"data/pipeline-2/in/seed_pages/{f}")
              for f in sorted(os.listdir(seeds)) if f.endswith(".csv")]

    for src, dst in pairs:
        target = os.path.join(out, dst)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, src), target)
    return [dst for _, dst in pairs]


if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    for path in export(out):
        print(path)
    print(f"-> {out} (lire A_LIRE.md)")
