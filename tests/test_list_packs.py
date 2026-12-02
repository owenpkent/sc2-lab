"""list_packs.py with a fake `requests`: incomplete runs exit 1 and keep the old output."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_data" / "list_packs.py"
_spec = importlib.util.spec_from_file_location("list_packs", _P)
lp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lp)

BASE = "http://blzdistsc2-a.akamaihd.net/"


class Resp:
    def __init__(self, status=200, data=None, headers=None):
        self.status_code, self._d, self.headers = status, data or {}, headers or {}

    def json(self):
        return self._d

    def raise_for_status(self):
        pass


def _fake(monkeypatch, page2=200, head_len="5000"):
    def get(url, headers=None, params=None, timeout=None):
        if url.endswith("base_url"):
            return Resp(data={"base_url": BASE})
        if url.endswith("search/archive"):
            pg = params["_page"]
            if pg == 2 and page2 != 200:
                return Resp(page2)
            return Resp(data={"pageCount": 2, "results": [{"key": {"href": f"http://m/{pg}"}}]})
        return Resp(data={"path": "Replays/pack" + url[-1] + ".zip"})

    fake = SimpleNamespace(
        get=get,
        post=lambda *a, **k: Resp(data={"access_token": "t"}),
        head=lambda url, **k: Resp(headers={"Content-Length": head_len}),
        auth=SimpleNamespace(HTTPBasicAuth=lambda a, b: None),
        compat=SimpleNamespace(urljoin=lambda b, p: b + p),
    )
    monkeypatch.setattr(lp, "requests", fake)
    monkeypatch.setattr(lp.time, "sleep", lambda s: None)


def _env(tmp_path):
    e = tmp_path / ".env"
    e.write_text("BLIZZARD_CLIENT_ID=a\nBLIZZARD_CLIENT_SECRET=b\n")
    return str(e)


def test_complete_run_writes_https_urls(tmp_path, monkeypatch):
    _fake(monkeypatch)
    out = tmp_path / "packs.tsv"
    assert lp.main(["x", _env(tmp_path), str(out), "4.9.2", "4.9.2"]) == 0
    lines = out.read_text().splitlines()
    assert len(lines) == 2 and all("\thttps://blzdistsc2-a.akamaihd.net/" in ln for ln in lines)
    assert not (tmp_path / "packs.tsv.tmp").exists()


def test_failed_later_search_page_keeps_old_output(tmp_path, monkeypatch):
    _fake(monkeypatch, page2=500)
    out = tmp_path / "packs.tsv"
    out.write_text("OLD\n")
    assert lp.main(["x", _env(tmp_path), str(out), "4.9.2", "4.9.2"]) == 1
    assert out.read_text() == "OLD\n"


def test_sizing_failure_keeps_old_output(tmp_path, monkeypatch):
    _fake(monkeypatch)
    monkeypatch.setattr(
        lp.requests, "head", lambda url, **k: Resp(status=503)
    )
    out = tmp_path / "packs.tsv"
    out.write_text("OLD\n")
    assert lp.main(["x", _env(tmp_path), str(out), "4.9.2", "4.9.2"]) == 1
    assert out.read_text() == "OLD\n"


def test_https_helper_only_rewrites_blizzard_host():
    assert lp.https(BASE + "a.zip").startswith("https://")
    assert lp.https("http://other.example/a.zip") == "http://other.example/a.zip"


def test_head_without_content_length_is_a_sizing_failure(tmp_path, monkeypatch):
    _fake(monkeypatch)
    monkeypatch.setattr(lp.requests, "head", lambda url, **k: Resp(headers={}))
    out = tmp_path / "packs.tsv"
    out.write_text("OLD\n")
    assert lp.main(["x", _env(tmp_path), str(out), "4.9.2", "4.9.2"]) == 1
    assert out.read_text() == "OLD\n"


def test_content_length_helper():
    assert lp.content_length(Resp(headers={"Content-Length": "12"})) == 12
    assert lp.content_length(Resp(headers={"Content-Length": "x"})) == -1
    assert lp.content_length(Resp(status=404, headers={"Content-Length": "12"})) == -1
