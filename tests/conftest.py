import importlib.util
import os
import sys

import pytest

# Mêmes tests à deux endroits :
#   plateforme commune : tests/pipeline2/  -> code dans src/exec_load/pipeline2/, load dans src/load/pipeline2/
#   dépôt du groupe    : tests/            -> code et load dans script/
HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.normpath(HERE).split(os.sep)[-2:] == ["tests", "pipeline2"]:
    ROOT = os.path.dirname(os.path.dirname(HERE))
    CODE_DIR = os.path.join(ROOT, "src", "exec_load", "pipeline2")
    LOAD_FILE = os.path.join(ROOT, "src", "load", "pipeline2", "load.py")
else:
    ROOT = os.path.dirname(HERE)
    CODE_DIR = os.path.join(ROOT, "script")
    LOAD_FILE = os.path.join(CODE_DIR, "load.py")
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)

# load.py sous un nom unique : le pipeline 3 a aussi un module `load`
_spec = importlib.util.spec_from_file_location("pipeline2_load", LOAD_FILE)
sys.modules["pipeline2_load"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sys.modules["pipeline2_load"])

# Pas de poller réseau pendant les tests
os.environ["MAOUSS_POLL_HOURS"] = "0"

# Extrait de clickstream frwiki (prev, curr, type, n)
CLICKSTREAM_ROWS = [
    ("other-search", "Emmanuel_Macron", "external", 1000),
    ("other-empty", "Emmanuel_Macron", "external", 400),
    ("other-search", "Rassemblement_national", "external", 300),
    ("Emmanuel_Macron", "Marine_Le_Pen", "link", 300),
    ("Marine_Le_Pen", "Rassemblement_national", "link", 200),
    ("Rassemblement_national", "Jordan_Bardella", "link", 150),
    ("Jordan_Bardella", "Marine_Le_Pen", "link", 120),
    ("Emmanuel_Macron", "Brigitte_Macron", "link", 90),
    ("Pain_au_chocolat", "Croissant", "link", 50),
    ("other-search", "Miss_France_2026", "external", 500),
    ("Miss_France_2026", "Emmanuel_Macron", "link", 10),
]


@pytest.fixture
def clickstream_file(tmp_path):
    path = tmp_path / "clickstream-frwiki-2026-01.tsv"
    path.write_text("".join(f"{p}\t{c}\t{t}\t{n}\n" for p, c, t, n in CLICKSTREAM_ROWS),
                    encoding="utf-8")
    return str(path)


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """Redirige data/pipeline-2/out/processed vers un dossier temporaire."""
    import pipeline
    processed = tmp_path / "processed"
    monkeypatch.setattr(pipeline, "PROCESSED_DIR", str(processed))
    monkeypatch.setattr(pipeline, "HISTORY_FILE", str(processed / "history.csv"))
    # mots-clés seuls : les tests ne dépendent pas du submodule
    monkeypatch.setattr(pipeline, "default_pages", lambda *args, **kwargs: {})
    return processed
