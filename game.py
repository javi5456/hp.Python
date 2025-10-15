# game.py
import math
import arcade
from config import (
    SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE,
    PLAYER_SPEED, TILE_SCALING,
    BULLET_SPEED, BULLET_LIFETIME, BULLET_DAMAGE
)
from world import load_level, find_spawn, get_walls
from entities import Player, Enemy, Bullet, draw_health_bar

class Game(arcade.Window):
    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
        arcade.set_background_color(arcade.color.DARK_SLATE_GRAY)

        # Cámara 3.x / 2.x
        try:
            from arcade.camera import Camera2D
            self.use_cam2d = True
            self.camera = Camera2D()
        except Exception:
            self.use_cam2d = False
            self.camera = arcade.Camera(SCREEN_WIDTH, SCREEN_HEIGHT)

        # Estado
        self.scene = None
        self.tile_map = None
        self.player = None
        self.enemies = arcade.SpriteList()
        self.bullets = arcade.SpriteList()
        self.physics = None
        self.walls = arcade.SpriteList()

        # Input
        self.h_up = self.h_down = self.h_left = self.h_right = False

        # Mouse (coords pantalla)
        self.mouse_x = 0
        self.mouse_y = 0

    def setup(self):
        self.scene, self.tile_map = load_level()

        # Player
        self.player = Player()
        px, py = find_spawn(self.tile_map, "player_start", (64 * TILE_SCALING, 64 * TILE_SCALING))
        self.player.center_x, self.player.center_y = px, py
        self.scene.add_sprite("Player", self.player)

        # Enemy
        enemy = Enemy()
        ex, ey = find_spawn(self.tile_map, "enemy_start", (px + 8 * TILE_SCALING, py))
        enemy.center_x, enemy.center_y = ex, ey
        self.enemies.append(enemy)
        self.scene.add_sprite("Enemies", enemy)

        # Walls y física
        self.walls = get_walls(self.scene)
        print("Paredes cargadas:", len(self.walls))
        self.physics = arcade.PhysicsEngineSimple(self.player, self.walls)

    # ---- Input teclado ----
    def on_key_press(self, key, modifiers):
        if key in (arcade.key.W, arcade.key.UP):    self.h_up = True
        if key in (arcade.key.S, arcade.key.DOWN):  self.h_down = True
        if key in (arcade.key.A, arcade.key.LEFT):  self.h_left = True
        if key in (arcade.key.D, arcade.key.RIGHT): self.h_right = True
        if key == arcade.key.SPACE:
            self.shoot_towards_cursor()
            if self.player:
                self.player.trigger_attack()  # << muestra el frame de ataque un instante

    def on_key_release(self, key, modifiers):
        if key in (arcade.key.W, arcade.key.UP):    self.h_up = False
        if key in (arcade.key.S, arcade.key.DOWN):  self.h_down = False
        if key in (arcade.key.A, arcade.key.LEFT):  self.h_left = False
        if key in (arcade.key.D, arcade.key.RIGHT): self.h_right = False

    # ---- Input mouse ----
    def on_mouse_motion(self, x: float, y: float, dx: float, dy: float):
        self.mouse_x, self.mouse_y = x, y

    # ---- Disparo hacia el cursor ----
    def shoot_towards_cursor(self):
        if not self.player:
            return
        # Convertir coordenadas de pantalla -> mundo
        mx, my = self.mouse_x, self.mouse_y
        if self.use_cam2d and hasattr(self.camera, "screen_to_world"):
            wx, wy = self.camera.screen_to_world(mx, my)
        else:
            # Aproximación (2.x): cámara centrada en el player
            view_left = self.player.center_x - self.width / 2
            view_bottom = self.player.center_y - self.height / 2
            wx, wy = mx + view_left, my + view_bottom

        # Dirección normalizada player -> cursor
        dx = wx - self.player.center_x
        dy = wy - self.player.center_y
        length = math.hypot(dx, dy)
        if length == 0:
            return
        nx, ny = dx / length, dy / length

        # Crear bala
        bullet = Bullet()
        bullet.center_x = self.player.center_x
        bullet.center_y = self.player.center_y
        bullet.vx = nx * BULLET_SPEED
        bullet.vy = ny * BULLET_SPEED
        bullet.life = BULLET_LIFETIME

        self.bullets.append(bullet)

    # ---- Update ----
    def on_update(self, dt: float):
        if not (self.player and self.physics):
            return

        # Movimiento player
        dx = (1 if self.h_right else 0) - (1 if self.h_left else 0)
        dy = (1 if self.h_up else 0) - (1 if self.h_down else 0)
        if dx and dy:
            inv = 2 ** 0.5
            self.player.change_x = (dx * PLAYER_SPEED) / inv
            self.player.change_y = (dy * PLAYER_SPEED) / inv
        else:
            self.player.change_x = dx * PLAYER_SPEED
            self.player.change_y = dy * PLAYER_SPEED

        # Física contra paredes
        self.physics.update()

        # 🔹 Actualizar animación del héroe cada frame
        self.player.update_animation(dt)

        # Cámara
        if self.use_cam2d:
            self.camera.position = (self.player.center_x, self.player.center_y)
        else:
            self.camera.move_to(
                (self.player.center_x - self.width // 2, self.player.center_y - self.height // 2), 0.2
            )

        # Actualizar balas (física propia simple)
        to_remove = []
        for b in self.bullets:
            b.center_x += b.vx * dt
            b.center_y += b.vy * dt
            b.life -= dt
            if b.life <= 0:
                to_remove.append(b)
                continue
            # Colisión con paredes
            if arcade.check_for_collision_with_list(b, self.walls):
                to_remove.append(b)
                continue
            # Colisión con enemigos
            hit_list = arcade.check_for_collision_with_list(b, self.enemies)
            if hit_list:
                for e in hit_list:
                    if hasattr(e, "data"):
                        e.data.hp = max(0, e.data.hp - BULLET_DAMAGE)
                to_remove.append(b)

        for b in to_remove:
            if b in self.bullets:
                b.remove_from_sprite_lists()

        # (Opcional) eliminar enemigos muertos
        for e in list(self.enemies):
            if hasattr(e, "data") and e.data.hp <= 0:
                e.remove_from_sprite_lists()

    # ---- Draw ----
    def on_draw(self):
        self.clear()
        if hasattr(self.camera, "use"):
            self.camera.use()

        if self.scene:
            self.scene.draw()

        # Balas encima del mapa y enemigos
        self.bullets.draw()

        # Barras de vida
        for e in self.enemies:
            ratio = e.data.hp / e.data.max_hp if hasattr(e, "data") else 1.0
            draw_health_bar(e, ratio)
