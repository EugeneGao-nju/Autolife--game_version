"""Load and validate the synthetic preview's scene graph."""
import json
from dataclasses import dataclass
from pathlib import Path

DIRECTIONS = {(1, 0): "+X", (-1, 0): "-X", (0, 1): "+Y", (0, -1): "-Y"}
DELTAS = {name: delta for delta, name in DIRECTIONS.items()}
FLOORS = {"wood", "stone", "grass", "path", "forest", "ruin"}
OBSTACLES = {"wood", "stone", "plant", "pillar"}
DECOR = {"rug", "grass", "gravel", "light"}
LINKS = frozenset(tuple(f"S{int(n):03}" for n in edge.split("-")) for edge in (
    "1-2", "2-3", "3-4", "4-5", "4-6", "3-7", "7-8", "7-9", "7-10",
    "10-11", "11-12", "12-13", "12-14", "10-15", "15-16", "16-17",
    "16-18", "18-19", "2-6", "8-10", "14-15",
))
NODES = frozenset(node for link in LINKS for node in link)


@dataclass(frozen=True)
class Portal:
    landing: tuple[int, int]
    outward: tuple[int, int]


@dataclass(frozen=True)
class Room:
    width: int
    height: int
    blocked: frozenset[tuple[int, int]]
    exits: dict[tuple[tuple[int, int], tuple[int, int]], tuple[str, tuple[int, int], str]]
    spawn: tuple[int, int]
    facing: str

    def walkable(self, x, y):
        return 0 <= x < self.width and 0 <= y < self.height and (x, y) not in self.blocked


def xy(point):
    x, y, z = point
    if any(type(axis) is not int for axis in (x, y, z)) or z != 0:
        raise ValueError("Expected an integer floor coordinate")
    return x, y


def reachable(room):
    seen = {room.spawn}
    queue = [room.spawn]
    for x, y in queue:
        for dx, dy in DIRECTIONS:
            point = x + dx, y + dy
            if point not in seen and room.walkable(*point):
                seen.add(point)
                queue.append(point)
    return seen


def inward(portal):
    dx, dy = portal.outward
    return DIRECTIONS[-dx, -dy]


def door(target, x, y, outward):
    dx, dy = DELTAS[outward]
    return dict(target=target, threshold=[x, y, 0], outward=outward, landing=[x-dx, y-dy, 0])


def load_maps(directory: Path):
    fixture = json.loads((directory / "scenes.json").read_text())
    study, corridor = fixture["scenes"]
    study["portals"] = [door("S002", 6, 9, "+Y")]
    corridor["portals"] = [door("S001", 2, 0, "-Y")]
    corridor["reserved"] = [dict(at=corridor["futureEnd"], label="庄园后续扩建")]
    scenes = {"S001": study, "S002": corridor}
    for path in sorted((directory / "initial-world").glob("l0[1-5].json")):
        for scene in json.loads(path.read_text())["scenes"]:
            scene_id = scene["id"]
            if scene_id not in NODES or scene_id in scenes:
                raise ValueError(f"Unexpected or duplicate scene {scene_id}")
            scenes[scene_id] = scene

    # Preserve the original corridor axis and its sealed relief at (2, 13).
    # The two new doors use distinct alcoves, oriented opposite the paired doors.
    for target, slot in (("S003", 0), ("S006", 1)):
        if target not in scenes:
            continue
        inbound, = [portal for portal in scenes[target]["portals"] if portal["target"] == "S002"]
        dx, dy = DELTAS[inbound["outward"]]
        outward = DIRECTIONS[-dx, -dy]
        x, y = {
            "+Y": (3 + slot, 13), "-Y": (slot * 3, 0),
            "+X": (4, 10 + slot), "-X": (0, 10 + slot),
        }[outward]
        corridor["portals"].append(door(target, x, y, outward))

    rooms = {}
    pairs = {}
    for scene_id, scene in scenes.items():
        w, h = scene["width"], scene["height"]
        if (type(w) is not int or type(h) is not int or w < 1 or h < 1 or w*h > 4096
                or scene["floor"] not in FLOORS or scene["facing"] not in DELTAS):
            raise ValueError(f"Invalid dimensions, floor or facing in {scene_id}")
        blocked = set()
        for item in scene.get("furniture", []):
            if item["rotation"] != 0:
                raise ValueError("Unsupported preview furniture rotation")
            ax, ay = item["anchor"]
            blocked.update((ax + dx, ay + dy) for dx, dy in fixture["objects"][item["object"]]["blocked"])
        for item in scene.get("obstacles", []):
            point = xy(item["at"])
            if item["kind"] not in OBSTACLES or point in blocked or not (0 <= point[0] < w and 0 <= point[1] < h):
                raise ValueError(f"Invalid obstacle in {scene_id}: {item}")
            blocked.add(point)
        room = rooms[scene_id] = Room(w, h, frozenset(blocked), {}, xy(scene["spawn"]), scene["facing"])
        if not room.walkable(*room.spawn):
            raise ValueError(f"Blocked spawn in {scene_id}")
        seen = reachable(room)
        threshold_cells = set()
        landings = set()
        for item in scene["portals"]:
            target = item["target"]
            threshold = x, y = xy(item["threshold"])
            landing = xy(item["landing"])
            outward = dx, dy = DELTAS[item["outward"]]
            expected = tuple(sorted((scene_id, target)))
            if (expected not in LINKS or (scene_id, target) in pairs or threshold in threshold_cells
                    or landing in landings or threshold not in seen or landing not in seen
                    or (0 <= x+dx < w and 0 <= y+dy < h) or landing != (x-dx, y-dy)):
                raise ValueError(f"Invalid portal {scene_id} -> {target}: {item}")
            threshold_cells.add(threshold)
            landings.add(landing)
            pairs[scene_id, target] = (threshold, Portal(landing, outward))
        if room.spawn in threshold_cells or threshold_cells & landings:
            raise ValueError(f"Spawn or landing on threshold in {scene_id}")
        for item in scene.get("reserved", []):
            x, y = point = xy(item["at"])
            if (point in threshold_cells or point not in seen or
                    (0 < x < w-1 and 0 < y < h-1) or not item["label"].strip()):
                raise ValueError(f"Invalid sealed marker in {scene_id}: {item}")
        for item in scene.get("decor", []):
            x, y = xy(item["at"])
            if item["kind"] not in DECOR or not (0 <= x < w and 0 <= y < h):
                raise ValueError(f"Invalid decoration in {scene_id}: {item}")

    for a, b in LINKS:
        if a not in rooms or b not in rooms:
            continue
        if (a, b) not in pairs or (b, a) not in pairs:
            raise ValueError(f"Missing paired portals {a} / {b}")
        threshold_a, portal_a = pairs[a, b]
        threshold_b, portal_b = pairs[b, a]
        rooms[a].exits[threshold_a, portal_a.outward] = (b, portal_b.landing, inward(portal_b))
        rooms[b].exits[threshold_b, portal_b.outward] = (a, portal_a.landing, inward(portal_a))
    for scene in scenes.values():
        scene["portals"] = [portal for portal in scene["portals"] if portal["target"] in scenes]
    return rooms, list(scenes.values())
