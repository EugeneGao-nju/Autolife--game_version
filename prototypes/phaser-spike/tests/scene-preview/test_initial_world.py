"""Exercise every approved portal and sealed exit through the real play API."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.request import urlopen

from server.scene_preview import APPLICATION_ID, ROOT, VERSION, create_app
from server.preview_maps import load_maps
from test_portal_save import live_client, move, position, state

DOC = Path(__file__).resolve().parents[4] / "docs/design/INITIAL_WORLD_STRUCTURE.md"
DELTAS = {"+X": (1, 0), "-X": (-1, 0), "+Y": (0, 1), "-Y": (0, -1)}
SEALED = {
    "S002": {"庄园后续扩建"},
    "S014": {"更远领地", "更多居民住宅"},
    "S017": {"森林深处"},
    "S019": {"遗迹地下"},
}


def walk(client, snapshot, goal, scene):
    goal = tuple(goal[:2])
    start = tuple(snapshot["position"][:2])
    blocked = {tuple(item["at"][:2]) for item in scene.get("obstacles", [])}
    footprints = {"shelf": [(0, 0), (1, 0)], "desk": [(0, 0), (1, 0), (2, 0)],
                  "bed": [(0, 0), (1, 0), (0, 1), (1, 1)]}
    for item in scene.get("furniture", []):
        x, y = item["anchor"]
        blocked.update((x+dx, y+dy) for dx, dy in footprints[item["object"]])
    paths = {start: []}
    queue = [start]
    for x, y in queue:
        if (x, y) == goal:
            break
        for dx, dy in DELTAS.values():
            to = x+dx, y+dy
            if to not in paths and to not in blocked and 0 <= to[0] < scene["width"] and 0 <= to[1] < scene["height"]:
                paths[to] = [*paths[x, y], (dx, dy)]
                queue.append(to)
    for dx, dy in paths[goal]:
        response = move(client, dx, dy, snapshot)
        assert response.status_code == 200, response.body
        snapshot = response.json()
    assert position(snapshot) == (scene["id"], [*goal, 0])
    return snapshot


def test_full_initial_world(tmp_path):
    design = DOC.read_text()
    names = dict(re.findall(r"^\| L\d+ [^|]+ \| (S\d+) \| ([^|]+?) \|", design, re.M))
    links = set(re.findall(r"^\| (S\d+) \| (S\d+) \| (?:基础|补充环路) \|", design, re.M))
    expected = {(a, b) for pair in links for a, b in (pair, pair[::-1])}
    assert len(names) == 19 and len(expected) == 42
    db = tmp_path / "full.sqlite3"
    with live_client(create_app(db)) as client:
        _, registry = load_maps(ROOT / "assets/scene-preview")
        scenes = {scene["id"]: scene for scene in registry}
        assert {key: scene["title"] for key, scene in scenes.items()} == names
        portals = {(key, door["target"]): door for key, scene in scenes.items() for door in scene["portals"]}
        assert set(portals) == expected
        assert {key: {item["label"] for item in scene["reserved"]}
                for key, scene in scenes.items() if scene.get("reserved")} == SEALED
        assert sum(len(scene.get("reserved", [])) for scene in scenes.values()) == 6
        visited, crossed = set(), set()
        snapshot = state(client)

        def cross(source, dest):
            nonlocal snapshot
            door = portals[source, dest]
            snapshot = walk(client, snapshot, door["threshold"], scenes[source])
            response = move(client, *DELTAS[door["outward"]], snapshot)
            assert response.status_code == 200, response.body
            snapshot = response.json()
            paired = portals[dest, source]
            assert position(snapshot) == (dest, paired["landing"])
            assert snapshot["facing"] == ("-" if paired["outward"][0] == "+" else "+") + paired["outward"][1]
            crossed.add((source, dest))

        def explore(scene_id):
            nonlocal snapshot
            visited.add(scene_id)
            room = scenes[scene_id]
            with urlopen(client.url + "/play/maps?scene=S019", timeout=3) as response:
                assert response.headers["cache-control"] == "no-store"
                visible, = json.load(response)["scenes"]
            assert visible["id"] == scene_id
            assert visible["title"] == room["title"]
            assert "futureArrival" not in visible and "futureEnd" not in visible
            assert visible["portals"] == [
                {"threshold": item["threshold"], "outward": item["outward"]}
                for item in room["portals"]
            ]
            for marker in room.get("reserved", []):
                x, y, _ = marker["at"]
                snapshot = walk(client, snapshot, marker["at"], room)
                for dx, dy in DELTAS.values():
                    if 0 <= x+dx < room["width"] and 0 <= y+dy < room["height"]:
                        continue
                    assert move(client, dx, dy, snapshot).status_code == 409
                    assert state(client) == snapshot
            for door in room["portals"]:
                dest = door["target"]
                if (scene_id, dest) in crossed:
                    continue
                cross(scene_id, dest)
                if dest not in visited:
                    explore(dest)
                cross(dest, scene_id)

        explore("S001")
        assert visited == set(names)
        assert crossed == expected
        assert snapshot["scene"] == "S001"


def test_existing_two_room_save_stays_writable(tmp_path):
    db = tmp_path / "old.sqlite3"
    with closing(sqlite3.connect(db)) as connection, connection:
        connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
        connection.execute(f"PRAGMA user_version={VERSION}")
        connection.execute("""CREATE TABLE preview_player (
            id INTEGER PRIMARY KEY CHECK (id=1),
            scene TEXT NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL,
            facing TEXT NOT NULL, revision INTEGER NOT NULL
        ) STRICT""")
        connection.execute("INSERT INTO preview_player VALUES (1, 'S002', 2, 13, '+Y', 81)")
    with live_client(create_app(db)) as client:
        saved = state(client)
        assert position(saved) == ("S002", [2, 13, 0])
        assert saved["writable"] and saved["revision"] == 81 and saved["facing"] == "+Y"
        assert move(client, 0, 1, saved).status_code == 409
        assert position(move(client, 0, -1, saved).json()) == ("S002", [2, 12, 0])



def test_missing_group_leaves_unpaired_door_sealed(tmp_path):
    assets = ROOT / "assets/scene-preview"
    (tmp_path / "scenes.json").write_bytes((assets / "scenes.json").read_bytes())
    groups = tmp_path / "initial-world"
    groups.mkdir()
    (groups / "l01.json").write_bytes((assets / "initial-world/l01.json").read_bytes())
    rooms, maps = load_maps(tmp_path)
    assert len(maps) == 6
    manor = json.loads((groups / "l01.json").read_text())["scenes"]
    hall = next(scene for scene in manor if scene["id"] == "S003")
    missing = next(door for door in hall["portals"] if door["target"] == "S007")
    door_key = tuple(missing["threshold"][:2]), DELTAS[missing["outward"]]
    assert door_key not in rooms["S003"].exits
    assert all(portal["target"] != "S007" for scene in maps for portal in scene["portals"])


def test_preview_panels_are_explicitly_unavailable(tmp_path):
    with live_client(create_app(tmp_path / "panels.sqlite3")) as client:
        with urlopen(client.url + "/play/panels", timeout=3) as response:
            assert response.headers["cache-control"] == "no-store"
            panels = json.load(response)
        assert set(panels) == {"world", "archive", "records", "audio"}
        assert all(set(value) == {"status", "detail"} for value in panels.values())
        assert all(value["status"] == "unavailable" for value in panels.values())
