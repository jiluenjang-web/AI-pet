import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from petrag.sources import (FileSource, HttpSource, ProfileError, SourceError,
                            load_profile, make_source, to_profile)
from petrag.sources.adapter import normalize_species

PETS_DIR = Path(__file__).resolve().parents[1] / "data" / "pets"


# ---------- FileSource ----------

def test_file_source_reads_sample():
    src = FileSource(PETS_DIR)
    assert "sample-cat-001" in src.list_ids()
    raw = src.get_pet("sample-cat-001")
    assert raw["pet"]["species"] == "cat"


def test_file_source_missing_and_bad_json(tmp_path):
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "list.json").write_text("[1, 2]", encoding="utf-8")
    src = FileSource(tmp_path)
    with pytest.raises(SourceError, match="找不到"):
        src.get_pet("nope")
    with pytest.raises(SourceError, match="JSON"):
        src.get_pet("bad")
    with pytest.raises(SourceError, match="物件"):
        src.get_pet("list")


def test_file_source_rejects_path_traversal(tmp_path):
    with pytest.raises(SourceError):
        FileSource(tmp_path).get_pet("../secret")


# ---------- adapter ----------

def test_sample_profiles_load():
    src = FileSource(PETS_DIR)
    for pet_id in src.list_ids():
        profile = load_profile(src, pet_id)
        assert profile["pet"]["species"] in ("dog", "cat")


def test_adapter_identity_mapping():
    raw = json.loads((PETS_DIR / "sample-cat-001.json").read_text("utf-8"))
    p = to_profile(raw)
    assert p["pet"]["species"] == "cat"
    assert p["pet"]["age_years"] == 7.0
    assert p["owner_report"]["allergies"] == ["雞肉"]
    assert p["observations"]["tongue"] == "舌色淡白、苔白膩"


def test_adapter_custom_field_map_for_unknown_server_format():
    # 模擬組員 server 的格式跟我們不一樣
    raw = {"animal": {"type": "貓", "age": "3"},
           "survey": {"allergy": "雞肉、牛肉", "memo": ""},
           "vision": {"tongue_desc": "舌紅"}}
    fmap = {"pet.species": "animal.type", "pet.age_years": "animal.age",
            "owner_report.allergies": "survey.allergy", "owner_report.notes": "survey.memo",
            "observations.tongue": "vision.tongue_desc"}
    p = to_profile(raw, field_map=fmap)
    assert p == {"pet": {"species": "cat", "age_years": 3.0},
                 "owner_report": {"allergies": ["雞肉", "牛肉"]},   # 空字串 notes 被略過
                 "observations": {"tongue": "舌紅"}}


def test_adapter_errors():
    with pytest.raises(ProfileError, match="物種"):
        to_profile({"pet": {}})
    with pytest.raises(ProfileError, match="不支援"):
        to_profile({"pet": {"species": "rabbit"}})
    with pytest.raises(ProfileError, match="數字"):
        to_profile({"pet": {"species": "dog", "weight_kg": "很重"}})


@pytest.mark.parametrize("value,expected", [("Cat", "cat"), ("貓", "cat"), ("犬", "dog"),
                                            (" dog ", "dog"), ("canine", "dog")])
def test_normalize_species(value, expected):
    assert normalize_species(value) == expected


# ---------- HttpSource（用本機假 server 測） ----------

PET = {"pet": {"species": "dog"}, "owner_report": {}, "observations": {}}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        routes = {"/pets/dog-1": (200, json.dumps(PET)),
                  "/pets/html": (200, "<html>"),
                  "/pets/list": (200, "[]")}
        code, body = routes.get(self.path, (404, "{}"))
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass


@pytest.fixture
def server_url():
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    srv.server_close()


def test_http_source_ok(server_url):
    src = HttpSource(server_url)
    assert src.get_pet("dog-1") == PET
    assert load_profile(src, "dog-1")["pet"]["species"] == "dog"


def test_http_source_errors(server_url):
    src = HttpSource(server_url)
    with pytest.raises(SourceError, match="404"):
        src.get_pet("missing")
    with pytest.raises(SourceError, match="不是 JSON"):
        src.get_pet("html")
    with pytest.raises(SourceError, match="物件"):
        src.get_pet("list")


def test_http_source_server_down():
    with pytest.raises(SourceError, match="連不到"):
        HttpSource("http://127.0.0.1:1", timeout=1).get_pet("x")


def test_http_source_quotes_id():
    assert HttpSource("http://h/").url_for("a/b c") == "http://h/pets/a%2Fb%20c"


# ---------- make_source ----------

def test_make_source():
    assert isinstance(make_source({"impl": "file", "dir": str(PETS_DIR)}), FileSource)
    s = make_source({"impl": "http", "url": "http://127.0.0.1:8000", "path": "/api/pet/{pet_id}"})
    assert isinstance(s, HttpSource) and s.url_for("7") == "http://127.0.0.1:8000/api/pet/7"
    with pytest.raises(ValueError, match="url"):
        make_source({"impl": "http"})
    with pytest.raises(ValueError, match="未知"):
        make_source({"impl": "ftp"})
