"""Check the review's version labels, coverage, and retained upstream decisions."""
from collections import Counter
from pathlib import Path
import re
import subprocess

baseline = "d62777d9848e21016b018962849c036fc46a33fb"
system = "docs/design/MAP_SYSTEM.md"
world = "docs/design/WORLD_ARCHITECTURE.md"
files = (
    system, world, "docs/design/MAP_DATA_CONTRACT.md", "docs/design/MAP_COMMAND_CONTRACT.md",
    "docs/design/TILED_COMPATIBILITY.md", "docs/test/MAP_ACCEPTANCE.md",
    "contracts/map.schema.json", "contracts/map_object.schema.json",
    "docs/test/MAP_DESIGN_REVIEW.md", "docs/test/MAP_DESIGN_REVIEW_FINAL.md",
)


def earlier(name):
    return subprocess.check_output(["git", "show", f"{baseline}:{name}"])


for name in files:
    assert Path(name).is_file(), name
assert not Path("docs/design/Autolife-map-spec-v1.0.0-rc.1.zip").exists()
decisions = rb"^\| D\d{2} \|.*$"
assert re.findall(decisions, earlier(system), re.M) == re.findall(decisions, Path(system).read_bytes(), re.M)
assert len(re.findall(decisions, earlier(system), re.M)) == 20
assert Path(world).read_bytes() == earlier(world)
assert len(re.findall(rb"^\|W-\d{3}\|", earlier(world), re.M)) == 44
history = "docs/test/MAP_DESIGN_REVIEW.md"
assert Path(history).read_bytes() == earlier(history)
for name in (system, "docs/design/MAP_DATA_CONTRACT.md", "docs/design/MAP_COMMAND_CONTRACT.md",
             "docs/design/TILED_COMPATIBILITY.md", "docs/test/MAP_ACCEPTANCE.md"):
    assert Path(name).read_text().splitlines()[0].endswith("v1.0.0"), name
matrix = Path("docs/design/TILED_COMPATIBILITY.md").read_text()
rows = re.findall(r"^\| (F\d\d) \| ([ABCD]) \|", matrix, re.M)
assert [i for i,_ in rows] == [f"F{i:02d}" for i in range(1,34)]
assert Counter(t for _,t in rows) == {"A":4,"B":20,"C":3,"D":6}
review = Path("docs/test/MAP_DESIGN_REVIEW_FINAL.md").read_text()
assert re.findall(r"^\| (M\d\d) \|",review,re.M) == [f"M{i:02d}" for i in range(1,14)]
print("PASS 20 map decisions, 44 world decisions, retained rc.2 report, 33 matrix rows, M01–M13, archive paths")
