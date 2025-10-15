# entities.py
import arcade
from dataclasses import dataclass
from config import HERO_SHEET, FRAME_W, FRAME_H, WALK_FPS, ATTACK_TIME, HERO_PNG, BULLET_SIZE
from PIL import Image

# ---- Compat Arcade 2.x / 3.x ----
def _rect_filled(cx: float, cy: float, w: float, h: float, color):
    if hasattr(arcade, "draw_rectangle_filled"):  # Arcade 2.x
        arcade.draw_rectangle_filled(cx, cy, w, h, color)
    elif hasattr(arcade, "draw_xywh_rectangle_filled"):  # Arcade 3.x
        arcade.draw_xywh_rectangle_filled(cx - w/2, cy - h/2, w, h, color)
    elif hasattr(arcade, "draw_lrtb_rectangle_filled"):
        arcade.draw_lrtb_rectangle_filled(cx - w/2, cx + w/2, cy + h/2, cy - h/2, color)

def draw_health_bar(sprite: arcade.Sprite, ratio: float, width: int = 24, height: int = 3):
    ratio = max(0.0, min(1.0, ratio))
    cx = sprite.center_x
    cy = sprite.center_y + 18
    _rect_filled(cx, cy, width, height, arcade.color.BLACK_OLIVE)
    life_w = width * ratio
    _rect_filled(cx - (width - life_w)/2, cy, life_w, height, arcade.color.AO)

def _load_sheet_tex(path: str, cols: int, rows: int, w: int, h: int):
    """
    Corta un spritesheet (rows x cols) con PIL y crea arcade.Texture por frame.
    Compatible con Arcade 2.x y 3.x (maneja ambas firmas del constructor).
    """
    im = Image.open(path).convert("RGBA")
    grid = []
    for r in range(rows):
        row = []
        for c in range(cols):
            x0, y0 = c * w, r * h
            crop = im.crop((x0, y0, x0 + w, y0 + h))

            # Arcade 3.x: Texture(image, name=None)
            # Arcade 2.x: Texture(name, image)
            try:
                tex = arcade.Texture(crop, name=f"hero_{r}_{c}")      # 3.x
            except TypeError:
                tex = arcade.Texture(f"hero_{r}_{c}", crop)            # 2.x

            row.append(tex)
        grid.append(row)
    return grid  # grid[row][col]


class Player(arcade.Sprite):
    """
    Héroe con animación:
    Filas: 0=down,1=left,2=right,3=up
    Cols: 0,1,2=walk frames; 3=attack
    """
    def __init__(self):
        super().__init__()
        self.scale = 1.0
        self.textures_grid = None

        if HERO_SHEET.exists():
            self.textures_grid = _load_sheet_tex(HERO_SHEET.as_posix(), cols=4, rows=4, w=FRAME_W, h=FRAME_H)
            # textura inicial
            self.texture = self.textures_grid[0][0]
        elif HERO_PNG.exists():
            self.texture = arcade.load_texture(HERO_PNG.as_posix())
        else:
            box = arcade.SpriteSolidColor(26, 26, arcade.color.WHITE)
            self.append_texture(box.textures[0])
            self.set_texture(0)

        # anim state
        self.facing = 0  # 0 down,1 left,2 right,3 up
        self.walk_time = 0.0
        self.attack_timer = 0.0

    def trigger_attack(self):
        """Muestra el frame de ataque un corto tiempo."""
        self.attack_timer = ATTACK_TIME

    def update_animation(self, dt: float = 1/60):
        if not self.textures_grid:
            return

        # facing por velocidad
        vx, vy = self.change_x, self.change_y
        if abs(vx) > abs(vy):
            self.facing = 2 if vx > 0 else 1
        elif abs(vy) > 0:
            self.facing = 3 if vy > 0 else 0

        if self.attack_timer > 0:
            self.attack_timer -= dt
            # frame de ataque es col 3
            self.texture = self.textures_grid[self.facing][3]
            return

        # caminar vs idle
        speed = (vx*vx + vy*vy) ** 0.5
        if speed > 1e-2:
            self.walk_time += dt
            frame = int(self.walk_time * WALK_FPS) % 3  # 0,1,2
        else:
            frame = 1  # idle en el frame central

        self.texture = self.textures_grid[self.facing][frame]

@dataclass
class EnemyData:
    max_hp: int = 100
    hp: int = 100

class Enemy(arcade.Sprite):
    def __init__(self):
        super().__init__()
        box = arcade.SpriteSolidColor(26, 26, arcade.color.RED_ORANGE)
        self.append_texture(box.textures[0])
        self.set_texture(0)
        self.data = EnemyData()

class Bullet(arcade.Sprite):
    def __init__(self, color=arcade.color.BANANA_YELLOW):
        super().__init__()
        box = arcade.SpriteSolidColor(BULLET_SIZE, BULLET_SIZE, color)
        self.append_texture(box.textures[0])
        self.set_texture(0)
        self.vx = 0.0
        self.vy = 0.0
        self.life = 0.0
