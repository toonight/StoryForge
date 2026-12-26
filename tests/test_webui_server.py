"""Tests for the web UI server: safe embedding, port handling, no killed processes."""

import json
import re
import shutil
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import pytest

from helpers import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))

import kanban_webui as webui


def make_project(root, title="Example", status="Backlog"):
    stories = root / ".kanban" / "stories"
    stories.mkdir(parents=True)
    (stories / "STORY-001.md").write_text(
        f"# STORY-001: {title}\n\n- **Status**: {status}\n", encoding="utf-8")
    return root / ".kanban"


@pytest.fixture
def serve():
    servers = []

    def start(kanban_dir, port=0, explicit=True):
        server, url = webui.open_server(kanban_dir, port, explicit)
        if server:
            servers.append(server)
            threading.Thread(target=server.serve_forever, daemon=True).start()
        return server, url

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def get(url, attempts=4):
    """Read a page, retrying only on timeouts.

    Some machines filter local HTTP traffic and occasionally stall a response,
    even one from Python's own http.server.
    """
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                return response.read().decode("utf-8")
        except socket.timeout:  # TimeoutError since Python 3.10
            if attempt == attempts - 1:
                raise


def test_serves_the_board(tmp_path, serve):
    _, url = serve(make_project(tmp_path, title="Été"))
    assert json.loads(get(url + "/api/board"))["stories"][0]["title"] == "Été"


def test_title_cannot_break_out_of_the_script(tmp_path, serve):
    _, url = serve(make_project(tmp_path, title="</script><script>alert(1)</script>"))
    page = get(url)
    assert "<script>alert(1)" not in page
    data = re.search(r"const DATA = (.*);\n", page).group(1)
    assert json.loads(data)["stories"][0]["title"] == "</script><script>alert(1)</script>"


def test_refuses_foreign_host_names(tmp_path, serve):
    """A web page could otherwise read the board through DNS rebinding."""
    server, url = serve(make_project(tmp_path))
    with pytest.raises(urllib.error.HTTPError) as refused:
        get(urllib.request.Request(url + "/api/board", headers={"Host": f"attacker.example:{server.server_port}"}))
    assert refused.value.code == 403
    assert get(urllib.request.Request(url, headers={"Host": f"localhost:{server.server_port}"}))


def test_finds_the_running_instance_despite_a_proxy(tmp_path, serve, monkeypatch):
    kanban_dir = make_project(tmp_path)
    _, url = serve(kanban_dir)
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    assert any(webui._is_same_project(url, kanban_dir) for _ in range(4))


def test_port_zero_picks_a_free_port(tmp_path, monkeypatch):
    make_project(tmp_path)
    asked = []

    def open_server(kanban_dir, port, explicit):
        asked.append((port, explicit))
        return None, "http://127.0.0.1:1"

    monkeypatch.setattr(webui, "open_server", open_server)
    monkeypatch.setattr(sys, "argv", ["kanban_webui.py", str(tmp_path), "--port", "0", "--no-browser"])
    webui.main()
    assert asked == [(0, True)]


@pytest.mark.skipif(not shutil.which("node"), reason="node not available")
def test_features_do_not_claim_stories_of_a_longer_id():
    source = (REPO_ROOT / "scripts" / "kanban_webui.py").read_text(encoding="utf-8")
    line = re.search(r"const stories = DATA\.stories\.filter\(.*\);", source).group(0)
    script = ('const DATA = {stories: [{feature: "FEAT-10 - Billing"}, {feature: "FEAT-1 - Core"}]};'
              'const f = {id: "FEAT-1"};' + line + "console.log(stories.map(s => s.feature).join())")
    result = subprocess.run(["node", "-e", script], capture_output=True, check=True)
    assert result.stdout.decode().strip() == "FEAT-1 - Core"


def test_same_project_reuses_the_running_instance(tmp_path, serve):
    kanban_dir = make_project(tmp_path)
    first, url = serve(kanban_dir)
    second, second_url = serve(kanban_dir, port=first.server_port)
    assert second is None
    assert second_url == url


def test_other_project_gets_the_next_port(tmp_path, serve):
    first, _ = serve(make_project(tmp_path / "a"))
    second, url = serve(make_project(tmp_path / "b", title="B"), port=first.server_port, explicit=False)
    assert second.server_port != first.server_port
    assert json.loads(get(url + "/api/board"))["stories"][0]["title"] == "B"


def test_foreign_program_keeps_its_port(tmp_path, serve):
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        port = other.getsockname()[1]
        with pytest.raises(OSError):
            serve(make_project(tmp_path), port=port, explicit=True)
        server, _ = serve(tmp_path / ".kanban", port=port, explicit=False)
        assert server.server_port != port


def test_nothing_in_the_script_kills_processes():
    source = (REPO_ROOT / "scripts" / "kanban_webui.py").read_text(encoding="utf-8")
    assert not re.search(r"taskkill|os\.kill|lsof", source)
