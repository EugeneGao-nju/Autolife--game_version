import json
import socket
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from threading import Thread
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
import uvicorn

from server.scene_preview import create_app


@dataclass
class Result:
    status_code: int
    body: bytes

    def json(self):
        return json.loads(self.body)


class Client:
    def __init__(self, address):
        self.url = f"http://{address[0]}:{address[1]}"

    def get(self, path):
        return self.request(path)

    def post(self, path, json):
        return self.request(path, json)

    def request(self, path, body=None):
        request = Request(self.url + path, json.dumps(body).encode() if body else None,
                          {"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=3) as response:
                return Result(response.status, response.read())
        except HTTPError as error:
            with error:
                return Result(error.code, error.read())


@contextmanager
def live_client(app):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = monotonic() + 5
            while not server.started and worker.is_alive() and monotonic() < deadline:
                sleep(0.01)
            assert server.started
            yield Client(listener.getsockname())
        finally:
            server.should_exit = True
            worker.join(5)
            assert not worker.is_alive()


def state(client):
    response = client.get("/play/state")
    assert response.status_code == 200
    return response.json()


def move(client, dx, dy, previous=None):
    previous = previous or state(client)
    return client.post("/play/move", json={
        "generation": previous["generation"], "revision": previous["revision"],
        "dx": dx, "dy": dy,
    })


def position(snapshot):
    return snapshot["scene"], snapshot["position"]


def test_portals_and_restart(tmp_path):
    db = tmp_path / "play.sqlite3"
    with live_client(create_app(db)) as client:
        assert position(state(client)) == ("S001", [6, 8, 0])
        assert position(move(client, 0, 1).json()) == ("S001", [6, 9, 0])
        threshold = state(client)
        assert move(client, 1, 1).status_code == 422
        assert state(client) == threshold
        assert position(move(client, 0, 1, threshold).json()) == ("S002", [2, 1, 0])
        assert move(client, 0, 1, threshold).status_code == 409
        assert position(move(client, 0, 1).json()) == ("S002", [2, 2, 0])
        saved = state(client)
    with live_client(create_app(db)) as client:
        assert position(state(client)) == position(saved)
        assert move(client, 0, -1, saved).status_code == 409
        for y in [1, 0]:
            assert position(move(client, 0, -1).json()) == ("S002", [2, y, 0])
        assert position(move(client, 0, -1).json()) == ("S001", [6, 8, 0])


@pytest.mark.parametrize("invalid", ["old", "position", "corrupt"])
def test_invalid_save_falls_back_without_modifying_source(tmp_path, invalid):
    db = tmp_path / "play.sqlite3"
    if invalid == "corrupt":
        db.write_bytes(b"invalid synthetic database")
    elif invalid == "old":
        with closing(sqlite3.connect(db)) as connection:
            connection.execute("CREATE TABLE world(id INTEGER PRIMARY KEY, body TEXT)")
    else:
        with live_client(create_app(db)):
            pass
        with closing(sqlite3.connect(db)) as connection, connection:
            connection.execute("UPDATE preview_player SET x = 999")
    original = db.read_bytes()
    with live_client(create_app(db)) as client:
        assert position(state(client)) == ("S001", [6, 8, 0])
        assert state(client)["writable"] is False
        assert move(client, 0, 1).status_code == 503
    assert db.read_bytes() == original


def test_failed_save_keeps_last_confirmation(tmp_path):
    db = tmp_path / "play.sqlite3"
    with live_client(create_app(db)) as client:
        assert move(client, 0, 1).status_code == 200
        previous = state(client)
        with closing(sqlite3.connect(db)) as connection:
            connection.execute("""CREATE TRIGGER fail_write AFTER UPDATE ON preview_player
                BEGIN SELECT RAISE(ABORT, 'synthetic write fault'); END""")
            assert move(client, 0, 1).status_code == 503
            assert state(client) == previous
            connection.execute("DROP TRIGGER fail_write")
        assert position(move(client, 0, 1).json()) == ("S002", [2, 1, 0])


def test_same_revision_cannot_commit_twice(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    db = tmp_path / "play.sqlite3"
    with live_client(create_app(db)) as client:
        initial = state(client)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda dx: move(client, dx, 0, initial), [-1, 1]))
        assert sorted(response.status_code for response in responses) == [200, 409]
        assert state(client) == next(response.json() for response in responses
                                     if response.status_code == 200)
