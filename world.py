# world.py
import arcade
from typing import Tuple, Optional
from config import TILE_SCALING, MAP_PATH, HITBOX

def load_level():
    walls_opts = {"use_spatial_hash": True}
    if HITBOX is not None:
        walls_opts["hit_box_algorithm"] = HITBOX

    layer_options = {
        "Walls": walls_opts,
        "Ground": {},
    }
    tile_map = arcade.load_tilemap(
        MAP_PATH.as_posix(),
        scaling=TILE_SCALING,
        layer_options=layer_options
    )
    scene = arcade.Scene.from_tilemap(tile_map)
    return scene, tile_map

def find_spawn(tile_map: arcade.TileMap, name: str,
               default_xy: Tuple[float, float]) -> Tuple[float, float]:
    objs = tile_map.object_lists.get("Spawns", []) if tile_map else []
    for obj in objs:
        if getattr(obj, "name", "") == name:
            return float(obj.center_x), float(obj.center_y)
    return default_xy

def get_walls(scene: arcade.Scene) -> arcade.SpriteList:
    return scene.get_sprite_list("Walls") or arcade.SpriteList()
