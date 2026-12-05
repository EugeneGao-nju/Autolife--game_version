import copy
import hashlib
import heapq
import json
import math
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
from importlib.metadata import version
from pathlib import Path

from jsonschema import Draft202012Validator

import io
import subprocess
import urllib.request
import zipfile

work = Path("prototypes/phaser-spike/.work/map-review-002/legacy")
work.mkdir(parents=True, exist_ok=True)
root = work / "rc2"
original = work / "original"
archive = subprocess.check_output(["git", "show", "b0b4acc492102b99c6e05f61f49ad8ac82fb7cc4:docs/design/Autolife-map-spec-v1.0.0-rc.1.zip"])
assert hashlib.sha256(archive).hexdigest() == "44747ac42b269aa75f9278d694f6fbafaca55b33a9cd2ebf20e7a035c1d07ceb"
with zipfile.ZipFile(io.BytesIO(archive)) as release:
    for name in ("contracts/map.schema.json", "contracts/map_object.schema.json"):
        source = original / name
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_bytes(release.read(name))
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(subprocess.check_output(["git", "show", f"d62777d9848e21016b018962849c036fc46a33fb:{name}"]))
sample = work / "tiled-upstream.tmx"
if not sample.exists():
    url = "https://raw.githubusercontent.com/mapeditor/tiled/v1.11.2/examples/isometric_grass_and_water.tmx"
    with urllib.request.urlopen(url, timeout=20) as response:
        sample.write_bytes(response.read(100_000))
assert hashlib.sha256(sample.read_bytes()).hexdigest() == "cee62611b56522503e8901d98fe90388a9df9a08fd7bbebc2fc17c622c419aaf"
passes = 0


def check(name, verdict):
    global passes
    assert verdict, name
    passes += 1
    print(f"PASS {passes:02d} {name}")


def project(x, y, z=0):
    return 100 + 32*(x-y), 50+16*(x+y)-32*z


def inverse(sx, sy):
    u, v = F(sx-100)/32, F(sy-50)/16
    return (u+v)/2, (v-u)/2


def pick(x, y):
    return tuple(math.floor(v+F(1, 2)) for v in inverse(x, y))


check("81 centre round trips", all(inverse(*project(x,y)) == (x,y)
      for x in range(-4,5) for y in range(-4,5)))
check("known z projection and three half-open edge/vertex cases",
      project(0,0,1) == (100,18)
      and pick(*project(-F(1,2), F(1,2))) == (0,1)
      and pick(*project(-F(1,2)-F(1,256), F(1,2))) == (-1,1)
      and pick(*project(F(1,2), -F(1,2))) == (1,0))
x, y = project(-2,3)
z, ax, ay, cx, cy = F(7,4), 23, 39, -11, 41
css_x, css_y = (ax+z*(x-cx))/2 + 7, (ay+z*(y-cy))/2 + 13
check("camera offset, 1.75 zoom and 2:1 CSS ratio",
      pick(cx+(2*(css_x-7)-ax)/z, cy+(2*(css_y-13)-ay)/z) == (-2,3))
near = math.nextafter(0.5, -math.inf)
check("float boundary counterexample observed", near < 0.5 and math.floor(near+0.5) == 1)

old = [[1,2,3],[4,5,6]]
expanded = [[0]*6 for _ in range(4)]
origin = (-2,-1)
for y, row in enumerate(old):
    for x, cell in enumerate(row):
        expanded[y-origin[1]][x-origin[0]] = cell
check("negative expansion preserves old coordinates and zero fill",
      expanded[1][2] == 1 and expanded[2][4] == 6 and expanded[0][0] == 0
      and expanded[0][-1] == 0)
check("indices require bounds before access", expanded[1][-1] == 0 and (-3-origin[0]) < 0)

rot = lambda v: (-v[1], v[0])
shape = (((0,0),(1,0),(1,1)), ((1,0),), (2,1), (1,0))
footprint, blocked, interaction, facing = shape
for _ in range(4):
    footprint, blocked = tuple(map(rot,footprint)), tuple(map(rot,blocked))
    interaction, facing = rot(interaction), rot(facing)
    if _ == 0:
        check("first rotation preserves blocked subset and rotates interaction facing",
              footprint == ((0,0),(0,1),(-1,1)) and set(blocked) <= set(footprint)
              and interaction == (-1,2) and facing == (0,1))
check("four rotations restore all spatial fields", (footprint,blocked,interaction,facing) == shape)


def edge(a,b):
    x,y = a
    if a[0] != b[0]:
        i = max(a[0],b[0])
        return (i,y),(i,y+1)
    j = max(a[1],b[1])
    return (x,j),(x+1,j)


check("negative coordinates, X/Y edge orientation, both directions",
      edge((-1,0),(0,0)) == edge((0,0),(-1,0)) == ((0,0),(0,1))
      and edge((-1,-1),(-1,0)) == edge((-1,0),(-1,-1)) == ((-1,0),(0,0)))
wall = edge((0,0),(1,0))
cells = {(x,y) for x in range(3) for y in range(2)}


def path(start, goal, door):
    def h(p):
        return abs(p[0]-goal[0])+abs(p[1]-goal[1])
    heap = [(h(start),0,start)]
    costs = {start:0}
    while heap:
        _, cost, a = heapq.heappop(heap)
        if a == goal:
            return cost
        if cost != costs[a]:
            continue
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            b = a[0]+dx,a[1]+dy
            if b not in cells or (door != 'open' and edge(a,b) == wall):
                continue
            if cost+1 < costs.get(b,math.inf):
                costs[b] = cost+1
                heapq.heappush(heap,(cost+1+h(b),cost+1,b))


check("wall and closed/locked doors are symmetric and A* detours 2→4",
      [path((0,0),(2,0),state) for state in ("open","closed","locked")] == [2,4,4]
      and path((2,0),(0,0),"closed") == 4)
cells = {(0,0),(1,0)}
check("closed door with no detour is unreachable both ways",
      path((0,0),(1,0),"closed") is None and path((1,0),(0,0),"closed") is None)

with tempfile.TemporaryDirectory(dir=original.parent) as tmp:
    db_path = Path(tmp)/"synthetic.sqlite3"
    with sqlite3.connect(db_path) as db:
        db.execute("create table occupied(cell integer primary key, actor text)")
        db.execute("create table reserve(cell integer primary key, actor text unique)")
        db.executemany("insert into occupied values (?,?)", [(0,"A"),(2,"B")])

    def reserve(actor, target):
        with sqlite3.connect(db_path) as db:
            db.execute("begin immediate")
            if db.execute("select 1 from occupied where cell=?", (target,)).fetchone():
                return False
            return db.execute("insert or ignore into reserve values (?,?)", (target,actor)).rowcount == 1

    check("opposite swap cannot reserve an occupied cell", not reserve("A",2) and not reserve("B",0))
    with ThreadPoolExecutor(2) as pool:
        result = list(pool.map(lambda a:reserve(a,1),("A","B")))
    check("two simultaneous reservations have exactly one winner", sum(result) == 1)
    try:
        with sqlite3.connect(db_path) as db:
            db.execute("begin immediate")
            db.execute("delete from reserve")
            db.execute("update occupied set cell=1 where actor='A'")
            raise RuntimeError("fault before commit")
    except RuntimeError:
        pass
    with sqlite3.connect(db_path) as db:
        check("SQLite fault rolls back occupancy and reservation together",
              db.execute("select cell from occupied order by cell").fetchall() == [(0,),(2,)]
              and db.execute("select cell from reserve").fetchall() == [(1,)])

# U footprint, actor standing in the hole. Pixel rectangles are a minimal synthetic asset.
behind, front, actor = ((0,-20,45,16), (-45,12,0,48), (-24,-8,24,32))
contains = lambda r,p: r[0] <= p[0] < r[2] and r[1] <= p[1] < r[3]
check("one depth key cannot satisfy rear<actor<front in a single furniture draw",
      contains(behind,(12,8)) and contains(actor,(12,8))
      and contains(front,(-12,20)) and contains(actor,(-12,20))
      and not any(order.index("rear") < order.index("actor") < order.index("front")
                  for order in (("actor","rear","front"),("rear","front","actor"))))

def schema(base,name):
    return json.loads((base/"contracts"/f"{name}.schema.json").read_text())


map_before,map_after = (schema(base,"map") for base in (original,root))
object_before,object_after = (schema(base,"map_object") for base in (original,root))
for validator_schema in (map_before,map_after,object_before,object_after):
    Draft202012Validator.check_schema(validator_schema)
check("four Draft 2020-12 metaschema validations", True)

# Minimal Tiled semantic fixture based on upstream isometric renderer and the project's source format.
tiled = dict(width=3,height=2,tileheight=32,tilewidth=64,orientation="isometric",
             data=[4,4,0,8,4,8], tilesets=[(4,1,"floor:wood"),(8,1,"floor:stone")],
             points=[(48,16), (16,48)])


def compile_fixture(source):
    assert source["orientation"] == "isometric"
    w,h,t = source["width"],source["height"],source["tileheight"]
    ground, dictionary, ids = [],{},{}
    sets = sorted(source["tilesets"])
    for index in range(h):
        row = []
        for encoded in source["data"][index*w:(index+1)*w]:
            if not 0 <= encoded <= 0xffffffff or encoded & 0xf0000000:
                raise ValueError("unsupported GID flags")
            gid = encoded & 0x0fffffff
            if gid == 0:
                row.append(0)
                continue
            eligible = [(first,count,asset) for first,count,asset in sets if first <= gid]
            if not eligible:
                raise ValueError("unknown GID")
            first,count,asset = eligible[-1]
            if gid-first >= count:
                raise ValueError("unknown local tile")
            key = asset, gid-first
            if key not in ids:
                ids[key] = len(ids)+1
                dictionary[str(ids[key])] = dict(asset_id=asset,walkable=True)
            row.append(ids[key])
        assert len(row) == w
        ground.append(row)
    positions=[]
    for X,Y in source["points"]:
        offset = (F(X,t)-F(1,2), F(Y,t)-F(1,2))
        if any(v.denominator != 1 for v in offset):
            raise ValueError("point off centre")
        positions.append([int(v) for v in offset]+[0])
    return dict(ground=ground,dictionary=dictionary,positions=positions)


compiled = compile_fixture(tiled)
check("Tiled 3×2 row order, points, empty GID and two firstgid ranges",
      compiled["ground"] == [[1,1,0],[2,1,2]] and compiled["positions"] == [[1,0,0],[0,1,0]])
check("Tiled object pixel (48,16) projects to (96,32)",
      (2*32+32*(F(48,32)-F(16,32)), 16*(F(48,32)+F(16,32))) == (96,32))
for invalid_gid in [0x80000004,0x40000004,0x20000004,0x10000004,5,3]:
    try:
        compile_fixture(tiled | {"data":[invalid_gid]+tiled["data"][1:]})
    except ValueError:
        continue
    raise AssertionError(invalid_gid)
check("Tiled rejects four flag bits and invalid GID boundaries", True)
dump = lambda data: json.dumps(data,sort_keys=True,separators=(",",":")).encode()
data = dump(compiled)
check("minimal fixture compile byte-stable after tileset permutation",
      data == dump(compile_fixture(tiled|{"tilesets":list(reversed(tiled["tilesets"]))})))
print("Tiled probe SHA256",hashlib.sha256(data).hexdigest())

map_sample = {"schema_version":1,"template_id":"sample","template_version":1,
              "metadata":{"name":"sample","category":"test"},
              "grid":{"width":3,"height":2,"orientation":"isometric_2_1","tile_width":64,"tile_height":32,"meters_per_cell":1},
              "tile_dictionary":compiled["dictionary"],
              "layers":{"ground":{"encoding":"dense","data":compiled["ground"]},"decoration":{"encoding":"sparse","data":[]}},
              "edges":[],"initial_entities":[],"spawn_points":[{"id":"start","position":[1,0,0]}],"portals":[],
              "trigger_regions":[],"render_policy":{"wall_mode":"cutaway","dynamic_occlusion":True}}
obj_sample = {"schema_version":1,"definition_id":"chair","definition_version":1,"display_name":"chair",
              "category":"furniture","spatial":{"anchor":[0,0],"footprint":[[0,0]],"blocked_cells":[[0,0]],"allowed_rotations":[0,90]},
              "interaction_points":[],"render":{"sprites":{"0":"chair:0","90":"chair:90"},"depth_mode":"anchor","occlusion_mode":"none"},"components":{}}
vmap, vobj = list(map(Draft202012Validator,(map_after,object_after)))
check("both legal examples pass revised schemas", vmap.is_valid(map_sample) and vobj.is_valid(obj_sample))
for before,after,base,mutation in [
    (map_before,vmap,map_sample,lambda a:a["tile_dictionary"].update({"1\n":{"asset_id":"bad","walkable":True}})),
    (map_before,vmap,map_sample,lambda a:a["spawn_points"][0].update(position=[-1,0,0])),
    (object_before,vobj,obj_sample,lambda a:a["render"]["sprites"].pop("90")),
]:
    mutant = copy.deepcopy(base)
    mutation(mutant)
    check("rc.1 accepted bad input; rc.2 rejects "+next(after.iter_errors(mutant)).message,
          Draft202012Validator(before).is_valid(mutant) and not after.is_valid(mutant))

for validator,base,mutation in [
    (vmap,map_sample,lambda a:a["grid"].update(tile_width=32)),
    (vmap,map_sample,lambda a:a["spawn_points"][0].update(position=[1,0,1])),
    (vobj,obj_sample,lambda a:a["spatial"].update(footprint=[[1,1]])),
    (vobj,obj_sample,lambda a:a.update(unknown=True)),
]:
    mutant=copy.deepcopy(base)
    mutation(mutant)
    assert not validator.is_valid(mutant)
check("four wrong geometry/unknown property structural negatives",True)
semantically_invalid = copy.deepcopy(map_sample)
semantically_invalid["layers"]["ground"]["data"] = [[99]]
check("ragged map and unresolved IDs intentionally require L2/L3",vmap.is_valid(semantically_invalid))
print(f"{passes} assertions groups passed; jsonschema {version('jsonschema')}; SQLite {sqlite3.sqlite_version}")
import base64
import struct
import xml.etree.ElementTree as ET
import zlib

upstream = ET.parse(original.parent/"tiled-upstream.tmx").getroot()
assert upstream.attrib["orientation"] == "isometric"
width,height = (int(upstream.attrib[k]) for k in ("width","height"))
layer = upstream.find("layer/data")
assert (layer.attrib["encoding"], layer.attrib["compression"]) == ("base64","zlib")
gids = struct.unpack(f"<{width*height}I",zlib.decompress(base64.b64decode(layer.text)))
tileset = upstream.find("tileset")
first,count = (int(tileset.attrib[k]) for k in ("firstgid","tilecount"))
rows = [[gid-first if gid else None for gid in gids[y*width:(y+1)*width]] for y in range(height)]
assert all(gid == 0 or first <= gid < first+count for gid in gids)
assert tileset.find("tileoffset").attrib == {"x":"0","y":"16"}
check("upstream TMX decoded 625 ground cells; nonzero tileset offset requires handling or rejection",
      (width,height,len(gids),len(rows)) == (25,25,625,25))
print("upstream normalized ground SHA256",hashlib.sha256(dump(rows)).hexdigest())
print(f"Total: {passes} assertion groups passed")
