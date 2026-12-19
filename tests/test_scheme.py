"""
schemes/pipeline-2.yaml doit décrire exactement ce que fait le code : c'est ce
fichier que la plateforme commune lit (dashboard, autres groupes).
"""
import inspect
import json
import os
import re

import networkx as nx
import pandas as pd
import pytest

yaml = pytest.importorskip("yaml")

import extrate
import graph
import pipeline
import pipeline2_load as load_module  # chargé par conftest.py
import relevant_pages

MONTH = "2026-01"

with open(os.path.join(extrate.PROJECT_ROOT, "schemes", "pipeline-2.yaml"), encoding="utf-8") as f:
    SCHEME = yaml.safe_load(f)

OUTS = {os.path.basename(o["filePath"]): o for o in SCHEME["out"]}
INS = {i["name"]: i for i in SCHEME["in"]}


def rel(path: str) -> str:
    """Chemin vu depuis la racine de la plateforme : data/..."""
    return "data/" + os.path.relpath(path, extrate.DATA_DIR).replace(os.sep, "/")


def yaml_path(entry: dict) -> str:
    return entry["filePath"].replace("[YYYY-MM]", MONTH)


def test_scheme_has_no_todo():
    assert "TODO" not in json.dumps(SCHEME)
    assert SCHEME["repo"].startswith("https://")
    assert SCHEME["members"]


def test_load_arguments_match_scheme():
    # convention de la plateforme : arguments de load() = bloc in puis bloc params du YAML,
    # dans cet ordre, et toujours passés par nom
    params = inspect.signature(load_module.load).parameters
    assert list(params) == list(INS) + [p["name"] for p in SCHEME["params"]]
    assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in params.values())


def test_input_paths():
    assert rel(extrate.clickstream_path(MONTH)) == yaml_path(INS["clickstream"])
    assert rel(relevant_pages.SHARED_PAGES_FILE) == yaml_path(INS["politic_related_pages"])
    seeds = INS["seed_pages"]["filePath"]
    assert seeds == rel(relevant_pages.SHARED_SEED_DIR) + "/[NOM].csv"


def test_output_dirs():
    assert rel(extrate.PROCESSED_DIR) == "data/pipeline-2/out/processed"
    assert rel(extrate.GOLD_DIR) == "data/pipeline-2/out/gold"
    for o in SCHEME["out"]:
        assert o["filePath"].startswith(("data/pipeline-2/out/processed/",
                                         "data/pipeline-2/out/gold/")), o["filePath"]


def test_api_load_graph_signature():
    (api,) = [a for a in SCHEME["api"] if a["name"] == "load_graph"]
    sig = inspect.signature(graph.load_graph)
    assert [p["name"] for p in api["in"]] == list(sig.parameters)
    for p in api["in"]:
        assert sig.parameters[p["name"]].annotation.__name__ == p["type"]
    ret = sig.return_annotation
    assert f"{ret.__module__.split('.')[0]}.{ret.__name__}" == api["out"]["type"]


@pytest.fixture
def platform(tmp_path, monkeypatch, clickstream_file):
    """Racine de plateforme temporaire : les sorties vont dans <tmp>/data/pipeline-2/out/."""
    data = tmp_path / "data"
    processed = data / os.path.relpath(extrate.PROCESSED_DIR, extrate.DATA_DIR)
    gold = data / os.path.relpath(extrate.GOLD_DIR, extrate.DATA_DIR)
    monkeypatch.setattr(pipeline, "PROCESSED_DIR", str(processed))
    monkeypatch.setattr(pipeline, "HISTORY_FILE", str(processed / "history.csv"))
    monkeypatch.setattr(load_module, "GOLD_DIR", str(gold))
    pages = data / "general" / "in" / "politic_related_pages.json"
    pages.parent.mkdir(parents=True)
    pages.write_text(json.dumps({"politic_related_pages": {"Brigitte_Macron": 0.99}}),
                     encoding="utf-8")
    seeds = data / "pipeline-2" / "in" / "seed_pages"
    seeds.mkdir(parents=True)
    (seeds / "pages.csv").write_text("ID;Url;Type\n0;https://fr.wikipedia.org/wiki/Jordan_Bardella;Candidate\n",
                                     encoding="utf-8")
    result = load_module.load(clickstream=clickstream_file, politic_related_pages=str(pages),
                              seed_pages=str(seeds), month=MONTH, gnn=False)
    assert result["pipeline"]["perimetre"]["pages_crawler"] == 2  # Brigitte_Macron + Jordan_Bardella
    assert result["gnn"] is None
    return tmp_path


def csv_columns(path) -> list:
    return list(pd.read_csv(path, nrows=0).columns)


def test_processed_outputs_match_scheme(platform):
    for name in ["edges.csv.gz", "history.csv"]:
        o = OUTS[name]
        path = platform / yaml_path(o)
        assert path.exists(), o["filePath"]
        assert csv_columns(path) == o["format"].split(","), name

    G = graph.load_graph(str(platform / yaml_path(OUTS["graph.json"])))
    assert isinstance(G, nx.DiGraph)

    with open(platform / yaml_path(OUTS["summary.json"]), encoding="utf-8") as f:
        summary = json.load(f)
    fmt = OUTS["summary.json"]["format"]
    declared = set(re.findall(r'"([a-z_0-9]+)":', fmt))
    produced = set(summary) | set(summary["perimetre"]) | set(summary["top10"][0])
    assert declared == produced


def test_gnn_outputs_match_scheme(platform, monkeypatch):
    pytest.importorskip("torch_geometric")
    import gnn
    monkeypatch.setattr(gnn, "GOLD_DIR", getattr(load_module, "GOLD_DIR"))
    monkeypatch.setattr(gnn, "GCN_EPOCHS", 5)
    monkeypatch.setattr(gnn, "GAT_EPOCHS", 5)
    gnn.run_gnn(MONTH, verbose=False)
    for name, o in OUTS.items():
        if "/gold/" not in o["filePath"]:
            continue
        path = platform / yaml_path(o)
        assert path.exists(), o["filePath"]
        if name.endswith(".csv"):
            assert csv_columns(path) == o["format"].split(","), name
