# client.py
import json, asyncio, threading, queue, time, math
import arcade
import websockets

# ---- Reutilizamos tus módulos del single-player ----
from config import SCREEN_WIDTH as WIDTH, SCREEN_HEIGHT as HEIGHT, SCREEN_TITLE, TILE_SCALING
from world import load_level, get_walls
from entities import Player  # tu sprite con capa roja y varita

# ----------------- CONFIG RED -----------------
SERVER_IP = "172.17.200.55"   # Cambiá por IP de la PC host
PORT = 8765
ROOM_URL = f"ws://{SERVER_IP}:{PORT}"
PLAYER_ID = "Jugador_" + str(int(time.time()) % 100000)

# ----------------- CÁMARA: Arcade 2.x/3.x -----------------
try:
    from arcade.camera import Camera2D  # Arcade 3.x
    USE_CAMERA2D = True
except Exception:
    USE_CAMERA2D = False

# ----------------- COLAS RED -----------------
recv_queue = queue.Queue()
send_queue = queue.Queue()

# ----------------- INPUT -----------------
keys = {"up": False, "down": False, "left": False, "right": False}


def ensure_scene_layer(scene: arcade.Scene, layer_name: str) -> arcade.SpriteList:
    """
    Crea/obtiene una SpriteList llamada `layer_name` de forma compatible
    con Arcade 2.x y 3.x (sin tocar atributos internos).
    """
    lst = None
    try:
        lst = scene.get_sprite_list(layer_name)
    except Exception:
        lst = None
    if not lst:
        # Crear la lista y devolverla
        scene.add_sprite_list(layer_name)
        lst = scene.get_sprite_list(layer_name)
    return lst


class Game(arcade.Window):
    def __init__(self):
        super().__init__(WIDTH, HEIGHT, f"{SCREEN_TITLE} - Cliente")
        arcade.set_background_color(arcade.color.DARK_SLATE_GRAY)

        # Mapa / escena
        self.scene: arcade.Scene | None = None
        self.tile_map = None
        self.walls = arcade.SpriteList()

        # Jugadores
        self.players: dict[str, Player] = {}   # pid -> Player()
        self.remote_layer: arcade.SpriteList | None = None
        self.my_id = PLAYER_ID

        # Networking
        self.net_status = "Conectando..."
        self.net_last_msg_time = time.time()

        # Para animar remotos: recordamos última pos y tiempo
        self._last_pos: dict[str, tuple[float, float]] = {}
        self._last_t: dict[str, float] = {}

        # Cámara
        if USE_CAMERA2D:
            self.camera = Camera2D()
        else:
            self.camera = arcade.Camera(WIDTH, HEIGHT)

    # Helpers cámara
    def cam_use(self):
        if hasattr(self.camera, "use"):
            self.camera.use()
        elif hasattr(self.camera, "activate"):
            self.camera.activate()

    def cam_end(self):
        if hasattr(self.camera, "end"):
            self.camera.end()
        elif hasattr(self.camera, "deactivate"):
            self.camera.deactivate()

    def setup(self):
        # Cargar tu mapa y escena
        self.scene, self.tile_map = load_level()
        self.walls = get_walls(self.scene)

        # Crear capa de jugadores remotos de forma segura
        self.remote_layer = ensure_scene_layer(self.scene, "RemotePlayers")

        # Crear mi jugador local (lo mostramos también en la misma capa)
        self.ensure_player(self.my_id, is_me=True)

    def ensure_player(self, pid: str, is_me: bool = False):
        if pid not in self.players:
            sp = Player()            # 👈 tu héroe con capa roja
            # sp.scale = 1.2  # opcional si lo querés más grande
            sp.center_x, sp.center_y = 64 * TILE_SCALING, 64 * TILE_SCALING
            self.players[pid] = sp
            # agregar a la capa de jugadores
            if self.remote_layer is not None:
                self.remote_layer.append(sp)

    # ---------- Input ----------
    def on_key_press(self, symbol, modifiers):
        if symbol in (arcade.key.UP, arcade.key.W):    keys["up"] = True
        if symbol in (arcade.key.DOWN, arcade.key.S):  keys["down"] = True
        if symbol in (arcade.key.LEFT, arcade.key.A):  keys["left"] = True
        if symbol in (arcade.key.RIGHT, arcade.key.D): keys["right"] = True

    def on_key_release(self, symbol, modifiers):
        if symbol in (arcade.key.UP, arcade.key.W):    keys["up"] = False
        if symbol in (arcade.key.DOWN, arcade.key.S):  keys["down"] = False
        if symbol in (arcade.key.LEFT, arcade.key.A):  keys["left"] = False
        if symbol in (arcade.key.RIGHT, arcade.key.D): keys["right"] = False

    # ---------- Update ----------
    def on_update(self, dt: float):
        # Recibir estado del servidor
        try:
            while True:
                state = recv_queue.get_nowait()
                self.net_last_msg_time = time.time()

                if state.get("type") == "net_status":
                    self.net_status = state.get("msg", "")
                    continue

                if state.get("type") == "state":
                    # Esperamos dict: { players: { pid: {x,y} , ... } }
                    players_data = state.get("players", {})
                    # Crear/actualizar sprites
                    for pid, p in players_data.items():
                        self.ensure_player(pid)
                        sp = self.players[pid]

                        # Animación por velocidad inferida
                        old = self._last_pos.get(pid, (sp.center_x, sp.center_y))
                        t0 = self._last_t.get(pid, time.time())
                        t1 = time.time()
                        dtp = max(1e-6, t1 - t0)

                        vx = (p["x"] - old[0]) / dtp
                        vy = (p["y"] - old[1]) / dtp

                        sp.change_x = vx
                        sp.change_y = vy
                        sp.center_x = p["x"]
                        sp.center_y = p["y"]
                        sp.update_animation(dt)

                        self._last_pos[pid] = (p["x"], p["y"])
                        self._last_t[pid] = t1

                    # Quitar desconectados
                    to_remove = [pid for pid in list(self.players.keys()) if pid not in players_data]
                    for pid in to_remove:
                        sp = self.players.pop(pid, None)
                        if sp:
                            sp.remove_from_sprite_lists()
                        self._last_pos.pop(pid, None)
                        self._last_t.pop(pid, None)
        except queue.Empty:
            pass

        # Cámara sigue a mi jugador si existe
        me = self.players.get(self.my_id)
        if me:
            if USE_CAMERA2D:
                self.camera.position = (me.center_x, me.center_y)
            else:
                self.camera.move_to((me.center_x - WIDTH // 2, me.center_y - HEIGHT // 2), 0.2)

        # Enviar inputs al servidor (para que simule)
        send_queue.put({
            "type": "input",
            "keys": {k: 1 if v else 0 for k, v in keys.items()}
        })

        # Timeout de estado
        if time.time() - self.net_last_msg_time > 2.0:
            self.net_status = "Sin datos del servidor..."

    # ---------- Draw ----------
    def on_draw(self):
        self.clear()
        self.cam_use()

        # Dibuja el mapa + layers
        if self.scene:
            self.scene.draw()

        # HUD
        self.cam_end()
        arcade.draw_text(
            f"Tú: {self.my_id}   Servidor: {SERVER_IP}:{PORT}   Estado: {self.net_status}",
            10, 10, arcade.color.WHITE, 12
        )


# ----------------- RED (asyncio) -----------------
async def net_loop():
    try:
        recv_queue.put({"type": "net_status", "msg": "Conectando..."})
        async with websockets.connect(ROOM_URL) as ws:
            recv_queue.put({"type": "net_status", "msg": "Conectado"})
            # Si tu server espera un hello, lo mandamos:
            await ws.send(json.dumps({"type": "hello", "id": PLAYER_ID}))

            async def recv_task():
                async for message in ws:
                    try:
                        state = json.loads(message)
                        recv_queue.put(state)
                    except Exception:
                        pass

            async def send_task():
                while True:
                    try:
                        data = send_queue.get_nowait()
                    except queue.Empty:
                        await asyncio.sleep(0.01)
                        continue
                    try:
                        await ws.send(json.dumps(data))
                    except Exception:
                        break

            await asyncio.gather(recv_task(), send_task())
    except Exception as e:
        recv_queue.put({"type": "net_status", "msg": f"Error conexión: {e}"})


def start_network_thread():
    def runner():
        asyncio.run(net_loop())
    t = threading.Thread(target=runner, daemon=True)
    t.start()


# ----------------- MAIN -----------------
if __name__ == "__main__":
    start_network_thread()
    game = Game()
    game.setup()
    arcade.run()
