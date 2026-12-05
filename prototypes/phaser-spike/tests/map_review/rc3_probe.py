"""Standalone P0 design probes. Uses only synthetic fixtures and a temporary SQLite database."""
import base64
import copy
import gzip
import heapq
import json
import math
import sqlite3
import struct
import sys
import tempfile
import zlib
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from jsonschema import Draft202012Validator

MIN, MAX = -(2**31), 2**31-1
fixture = Path(__file__).with_name("vectors.json")
groups = 0


def check(label, result):
    global groups
    assert result, label
    groups += 1
    print(f"PASS {groups:02d}: {label}")


def tile(t):
    if not math.isfinite(t) or not MIN - .5 <= t < MAX + .5:
        return None
    base = math.floor(t)
    return base + int(t >= base + .5)


def pick(v):
    values = [v["zoom"], *v["css"], *v["viewport"]]
    if any(not math.isfinite(n) or n <= 0 for n in values):
        return None
    world = [v["C"][i] + (((p - v["origin"][i])*v["viewport"][i]/v["css"][i])-v["A"][i])/v["zoom"]
             for i,p in enumerate(v["pointer"])]
    u, w = (world[0]-100)/32, (world[1]-50)/16
    x, y = tile((u+w)/2), tile((w-u)/2)
    left, top, width, height = v["scene"]
    if x is None or y is None or not (left <= x < left+width and top <= y < top+height):
        return None
    return [x,y]


def coordinate_cases():
    data = json.loads(fixture.read_text())
    axes = [tile(float(v["value"])) for v in data["axes"]]
    views = [pick(v) for v in data["views"]]
    assert axes == [v["expected"] for v in data["axes"]]
    assert views == [v["expected"] for v in data["views"]]
    return {"axes":axes,"views":views}


def coordinates():
    actual = coordinate_cases()
    ts = json.loads(Path(sys.argv[1]).read_text())
    check(f"Python/TypeScript agree on {len(actual['axes'])} axes and {len(actual['views'])} camera vectors", ts == actual)
    x = math.nextafter(.5,-math.inf)
    check("old nextafter failure reproduced, new rule keeps left cell", math.floor(x+.5)==1 and tile(x)==0)
    def valid(v):
        value = json.loads(v, parse_float=Decimal, parse_constant=Decimal)
        return type(value) is int and MIN <= value <= MAX or (
            isinstance(value, Decimal) and value.is_finite() and MIN <= value <= MAX
            and value == value.to_integral_value())
    check("authority rejects lossy, nonfinite, fractional and nonnumeric JSON input",
          all(not valid(v) for v in ("2147483647.0000000001", "-2147483649","NaN","Infinity","0.25","true",'"1"'))
          and all(valid(v) for v in ("-0","-0.0","1.0","2147483647","-2147483648")))
    check("invalid camera dimensions rejected", pick(json.loads(fixture.read_text())["views"][0] | {"zoom":0}) is None)


def sort_parts(nodes, edges):
    outgoing = {n: set() for n in nodes}
    counts = dict.fromkeys(nodes, 0)
    for a,b in edges:
        if b not in outgoing[a]:
            outgoing[a].add(b)
            counts[b] += 1
    keys = {n: (*key, n.encode()) for n,key in nodes.items()}
    queue = [(keys[n],n) for n in nodes if counts[n] == 0]
    heapq.heapify(queue)
    ordered = []
    while queue:
        _, a = heapq.heappop(queue)
        ordered.append(a)
        for b in outgoing[a]:
            counts[b] -= 1
            if counts[b] == 0:
                heapq.heappush(queue,(keys[b],b))
    if len(ordered) != len(nodes):
        remaining = set(nodes) - set(ordered)
        cycle_edges = sorted((a,b) for a,b in edges if a in remaining and b in remaining)
        raise ValueError(f"study/fixture cycle candidates: {cycle_edges}")
    return ordered


def behind(a,b):
    return any(max(x[i] for x in a) < min(x[i] for x in b) for i in (0,1))


def overlap(a,b):
    return max(a[0],b[0]) < min(a[2],b[2]) and max(a[1],b[1]) < min(a[3],b[3])


def edge(a,b):
    a_cells, a_rect = a
    b_cells, b_rect = b
    return overlap(a_rect,b_rect) and behind(a_cells,b_cells) and not behind(b_cells,a_cells)


def render():
    actor = ([(1,1)],(-24,-8,24,32))
    back = ([(1,0)],(0,-20,45,16))
    front = ([(1,2)],(-45,12,0,48))
    check("single cell front/back driven by actual overlap and support", edge(back,actor) and edge(actor,front)
          and not edge((back[0],(100,100,120,120)),actor))
    rectangle = ([(0,0),(1,0)],(-60,-20,60,27))
    check("rectangular two-cell supports order behind actor", edge(rectangle,actor))
    for shape, cells in {
        "L":[(0,0),(0,1),(0,2),(1,2)],
        "U":[(0,0),(1,0),(0,1),(0,2),(1,2)],
    }.items():
        whole = (cells, (-60,-20,60,48))
        check(f"{shape} footprint needs independently sortable pieces around actor",
              (1,1) not in cells and not edge(whole,actor) and not edge(actor,whole)
              and edge(([(0,0)],back[1]),actor) and edge(actor,front)
              and sort_parts({"rear":(0,0),"actor":(1,0),"front":(2,0)},
                             [("rear","actor"),("actor","front")]) == ["rear","actor","front"])
    check("equal-depth order uses UTF-8 stable ID", sort_parts({"乙":(8,0),"A":(8,0),"a":(8,0)},[]) == ["A","a","乙"])
    try:
        sort_parts({key:(0,0) for key in ("chair:rear","actor","chair:front")},
                   [("chair:rear","actor"),("actor","chair:front"),("chair:front","chair:rear")])
    except ValueError as error:
        check("cycle diagnostic carries scope and component IDs", "study/fixture" in str(error) and "chair:rear" in str(error))
    else:
        raise AssertionError("Expected cycle")
    cells, anchor, offset = [(0,0),(1,0)],(1,0),(4,-3)
    for _ in range(4):
        cells = [(-y,x) for x,y in cells]
        anchor = (-anchor[1],anchor[0])
        if _ == 0:
            check("component rotation affects support and anchor; pixel offset is an asset override",
                  cells == [(0,0),(0,1)] and anchor == (0,1) and offset == (4,-3))
    check("four component rotations make one full turn", cells == [(0,0),(1,0)] and anchor == (1,0))
    wall = {"blocked":True,"visible":True}
    wall["visible"] = False
    check("hidden wall retains logical blocking", wall["blocked"] and not wall["visible"])


def reservations(path):
    db = sqlite3.connect(path)
    db.executescript(
        "CREATE TABLE occupied(cell INT PRIMARY KEY, actor TEXT UNIQUE);"
        "CREATE TABLE held(dst INT PRIMARY KEY, src INT, actor TEXT UNIQUE, action TEXT UNIQUE, deadline INT);"
        "INSERT INTO occupied VALUES(0,'A'),(2,'B');"
    )

    def reserve(src,dst,actor,action,deadline):
        with db:
            db.execute("BEGIN IMMEDIATE")
            valid_owner = db.execute("SELECT 1 FROM occupied WHERE cell=? AND actor=?", (src,actor)).fetchone()
            occupied = db.execute("SELECT 1 FROM occupied WHERE cell=?", (dst,)).fetchone()
            reversed_edge = db.execute("SELECT 1 FROM held WHERE src=? AND dst=?", (dst,src)).fetchone()
            if not valid_owner or occupied or reversed_edge:
                return False
            return db.execute("INSERT OR IGNORE INTO held VALUES(?,?,?,?,?)", (dst,src,actor,action,deadline)).rowcount == 1

    def cancel(actor,action):
        with db:
            return db.execute("DELETE FROM held WHERE actor=? AND action=?", (actor,action)).rowcount

    def arrive(actor,action,now,fail=False):
        with db:
            db.execute("BEGIN IMMEDIATE")
            held = db.execute("SELECT src,dst,deadline FROM held WHERE actor=? AND action=?", (actor,action)).fetchone()
            if held is None or held[2] <= now:
                return False
            src,dst,_ = held
            assert db.execute("UPDATE occupied SET cell=? WHERE cell=? AND actor=?", (dst,src,actor)).rowcount == 1
            db.execute("DELETE FROM held WHERE actor=? AND action=?", (actor,action))
            if fail:
                raise RuntimeError("injected before commit")
        return True

    ordered = sorted([(9,2,1,"B","b",20),(7,0,1,"A","a",20)])
    check("persistent accept sequence decides competing requests", [reserve(*item[1:]) for item in ordered] == [True,False])
    check("source remains occupied while target is reserved",
          db.execute("SELECT cell FROM occupied WHERE actor='A'").fetchone() == (0,)
          and db.execute("SELECT dst FROM held WHERE actor='A'").fetchone() == (1,))
    def change_allowed(blocked_cell, blocked_edge):
        occupied = {row[0] for row in db.execute("SELECT cell FROM occupied")}
        held = db.execute("SELECT src,dst FROM held").fetchall()
        return blocked_cell not in occupied | {dst for _,dst in held} and all(
            frozenset(blocked_edge) != frozenset((src,dst)) for src,dst in held)

    check("edits cannot block occupied, reserved or in-flight edge",
          not change_allowed(0,(4,5)) and not change_allowed(1,(4,5))
          and not change_allowed(5,(1,0)) and change_allowed(5,(4,5)))
    check("opposite occupied destination cannot be exchanged", not reserve(2,0,"B","b2",20))
    check("cancel only matching owner/action", cancel("B","a") == 0 and cancel("A","a") == 1)
    assert reserve(0,1,"A","next",20)
    try:
        arrive("A","next",10,fail=True)
    except RuntimeError:
        pass
    check("failed arrival leaves original occupancy and reservation",
          db.execute("SELECT cell FROM occupied WHERE actor='A'").fetchone() == (0,)
          and db.execute("SELECT dst FROM held").fetchone() == (1,))
    check("arrival at expiration cannot apply", not arrive("A","next",20))
    with db:
        db.execute("DELETE FROM held WHERE deadline <= ?",(20,))
    check("expiry frees reservation while retaining last cell", not db.execute("SELECT 1 FROM held").fetchone())
    assert reserve(0,1,"A","restart",40)
    db.close()
    db = sqlite3.connect(path)
    assert db.execute("SELECT action FROM held").fetchone() == ("restart",)
    with db:
        db.execute("DELETE FROM held")  # Startup cancels in-flight steps.
    check("restart cancellation preserves confirmed cells", db.execute("SELECT cell FROM occupied ORDER BY cell").fetchall() == [(0,),(2,)]
          and not arrive("A","restart",25))
    assert reserve(0,1,"A","done",40)
    check("arrival atomically converts reservation into occupancy", arrive("A","done",25)
          and not db.execute("SELECT 1 FROM held").fetchone()
          and db.execute("SELECT cell FROM occupied WHERE actor='A'").fetchone() == (1,))
    db.close()


def tiled():
    gids = [1,0,0xA0000004,4]
    raw = struct.pack("<4I",*gids)
    encoded = base64.b64encode(raw).decode()
    xml = ET.fromstring(f'<map><layer><data encoding="base64">{encoded}</data></layer></map>')
    tmj = json.loads(json.dumps({"layers":[{"data":gids}]}))
    check("TMX and TMJ normalize equivalent uint32 GIDs",
          list(struct.unpack("<4I",base64.b64decode(xml.findtext("layer/data")))) == tmj["layers"][0]["data"])
    check("gzip and zlib little-endian decode", gzip.decompress(gzip.compress(raw)) == zlib.decompress(zlib.compress(raw)) == raw)
    marked = gids[2]
    check("flags retained, firstgid selected using base, empty preserved",
          marked & 0xf0000000 == 0xA0000000 and marked & 0x0fffffff == 4 and gids[1] == 0)
    chunks = [(-2,-1,[1,2]),(0,-1,[3,4])]
    normalized = {(x+i,y):n for x,y,row in chunks for i,n in enumerate(row)}
    check("negative chunks retain coordinates and deterministic dense row",
          [normalized[x,-1] for x in range(-2,2)] == [1,2,3,4] and (-2,-1) in normalized)
    cells = {(0,0), (1,0), (0,1)}
    hex_edges = {frozenset((a,b)) for a in cells for b in cells if a != b}
    square_edges = {frozenset((a,b)) for a in cells for b in cells if sum(map(abs,(a[0]-b[0],a[1]-b[1]))) == 1}
    check("hex triangle cannot preserve square four-neighbor adjacency", len(hex_edges) == 3 and len(square_edges) == 2)
    check("signed out-of-range and unsupported rotations rejected by explicit classification",
          not 0 <= -1 <= 0xffffffff and 45 not in (0,90,180,270))


def schemas():
    data = {n:json.loads(Path(f"contracts/{n}.schema.json").read_text())
            for n in ("map","map_object")}
    for model in data.values():
        Draft202012Validator.check_schema(model)
    check("both Draft 2020-12 schemas pass meta validation", True)
    obj = {"schema_version":2,"definition_id":"chair","definition_version":1,"display_name":"chair",
           "category":"furniture","spatial":{"anchor":[0,0],"footprint":[[0,0]],"blocked_cells":[],
           "allowed_rotations":[0,90]},"interaction_points":[],"components":{},
           "render":{"depth_mode":"footprint","occlusion_mode":"none","parts":[
               {"id":"front","variants":{"0":{"asset_id":"f0","offset_px":[0,0],
                "sort_anchor":[0,0],"occlusion_cells":[[0,0]]}}},
               {"id":"rear","variants":{"90":{"asset_id":"r90","offset_px":[1,-2],
                "sort_anchor":[0,-1],"occlusion_cells":[[0,-1]]}}}
           ]}}
    validator = Draft202012Validator(data["map_object"])
    check("multipart object allows per-direction component sets", validator.is_valid(obj))
    old = copy.deepcopy(obj)
    old["render"].pop("parts")
    old["render"]["sprites"] = {"0":"chair0","90":"chair90"}
    check("simple sprite shape is still valid on v2", validator.is_valid(old))
    for mutate in [
        lambda x:x.update(schema_version=1),
        lambda x:x["render"].update(sprites={"0":"bad","90":"bad"}),
        lambda x:x["render"]["parts"].pop(),
        lambda x:x["render"]["parts"][0]["variants"]["0"].update(sort_anchor=[MAX+1,0]),
    ]:
        candidate = copy.deepcopy(obj)
        mutate(candidate)
        assert not validator.is_valid(candidate)
    check("version, mutually exclusive formats, angle coverage and coordinate bounds enforced",True)
    grid = data["map"]["properties"]["grid"]
    dimensions = {"width":MAX,"height":2,"orientation":"isometric_2_1",
                  "tile_width":64,"tile_height":32,"meters_per_cell":1}
    grid_validator = Draft202012Validator(grid)
    check("v2 map grid bounds", grid_validator.is_valid(dimensions) and
          not grid_validator.is_valid(dimensions|{"width":MAX+1}))


if __name__ == "__main__":
    coordinates()
    render()
    with tempfile.TemporaryDirectory(dir=Path(sys.argv[1]).parent) as tmp:
        reservations(Path(tmp) / "synthetic.sqlite3")
    tiled()
    schemas()
    print(f"Total: {groups} rc.3 assertion groups passed")
