# config.py
from pathlib import Path

# Ventana
SCREEN_WIDTH, SCREEN_HEIGHT = 960, 540
SCREEN_TITLE = "Arcade 2D — modular"

# Juego
PLAYER_SPEED = 60          # lento
TILE_SCALING = 5.0         # agranda el mapa x5

# Proyectiles
BULLET_SPEED = 800.0        # px/seg
BULLET_LIFETIME = 1.5      # segundos
BULLET_SIZE = 32            # px (sin escalar)
BULLET_DAMAGE = 100

# Rutas
ASSETS = Path(__file__).parent / "assets"
MAP_PATH = ASSETS / "maps" / "level1.json"
HERO_PNG = ASSETS / "sprites" / "hero.png"
HERO_SHEET = Path(__file__).parent / "assets" / "sprites" / "hero_sheet.png"
FRAME_W = 32
FRAME_H = 32
WALK_FPS = 8.0          # velocidad de anim de caminar
ATTACK_TIME = 0.18      # segundos que se muestra el frame de ataque
# Hitbox enum (Arcade 3.x). En 2.x no existe.
try:
    from arcade.hitbox import HitBoxAlgorithm
    HITBOX = HitBoxAlgorithm.SIMPLE
except Exception:
    HITBOX = None
