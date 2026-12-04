import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Room = Literal["study", "hall"]
PositiveSize = Annotated[int, Field(gt=0)]
Point = Annotated[list[int], Field(min_length=2, max_length=2)]


class SceneMap(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    spawn: Point
    portal: Point
    walls: list[Point]
    target: Room


class WorldMap(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    width: PositiveSize
    height: PositiveSize
    tileWidth: PositiveSize
    tileHeight: PositiveSize
    scenes: dict[Room, SceneMap]

    @model_validator(mode="after")
    def check_layout(self):
        if self.scenes.keys() != {"study", "hall"}:
            raise ValueError("Both study and hall scenes are required")
        for name, scene in self.scenes.items():
            for kind, points in (("spawn", [scene.spawn]), ("portal", [scene.portal]), ("wall", scene.walls)):
                if any(not (0 <= x < self.width and 0 <= y < self.height) for x, y in points):
                    raise ValueError(f"{name}: {kind} outside map bounds")
            if len({tuple(wall) for wall in scene.walls}) != len(scene.walls):
                raise ValueError(f"{name}: duplicate walls")
            if scene.spawn in scene.walls or scene.portal in scene.walls or scene.spawn == scene.portal:
                raise ValueError(f"{name}: spawn and portal must be distinct and walkable")
            if scene.target == name:
                raise ValueError(f"{name}: portal must target the other scene")
        return self


def validate_maps(world, tiled):
    layout = WorldMap.model_validate(world)
    dimensions = dict(width=layout.width, height=layout.height)
    if not isinstance(tiled, dict) or any(tiled.get(key) != value for key, value in {
        **dimensions, "orientation": "isometric", "infinite": False,
        "tilewidth": layout.tileWidth, "tileheight": layout.tileHeight,
    }.items()):
        raise ValueError("Tiled map dimensions or orientation do not match world.json")

    walls = {tuple(point) for point in layout.scenes["study"].walls}
    expected = {
        "floor": [1] * (layout.width * layout.height),
        "walls": [int((x, y) in walls) for y in range(layout.height) for x in range(layout.width)],
    }
    layers = tiled.get("layers")
    if not isinstance(layers, list) or len(layers) != len(expected):
        raise ValueError("Tiled map requires floor and walls layers")
    for layer in layers:
        if not isinstance(layer, dict) or not isinstance(layer.get("name"), str):
            raise ValueError("Invalid Tiled layer")
        name = layer["name"]
        data = layer.get("data")
        if (layer.get("type") != "tilelayer" or any(layer.get(k) != v for k, v in dimensions.items())
                or name not in expected or not isinstance(data, list)
                or any(type(gid) is not int for gid in data) or data != expected.pop(name)):
            raise ValueError(f"Tiled {name} layer does not match world.json")

    tilesets = tiled.get("tilesets")
    if not isinstance(tilesets, list) or len(tilesets) != 1 or not isinstance(tilesets[0], dict):
        raise ValueError("Tiled map requires one diamond tileset")
    if any(tilesets[0].get(key) != value for key, value in {
        "name": "diamond", "firstgid": 1, "image": "diamond.png", "tilecount": 1,
        "tilewidth": layout.tileWidth, "tileheight": layout.tileHeight,
    }.items()):
        raise ValueError("Invalid Tiled diamond tileset")
    return layout.model_dump()


def load_maps(assets):
    return validate_maps(
        json.loads((assets / "world.json").read_text()),
        json.loads((assets / "study.tiled.json").read_text()),
    )
