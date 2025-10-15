# client.py
import json, asyncio, threading, queue, time
import arcade
import websockets

# ----------------- CONFIG -----------------
WIDTH, HEIGHT = 960, 540

# Cambiá esta IP por la de la PC host (sin puerto)
SERVER_IP = "127.0.0.1"       # ej: "192.168.0.23"
PORT = 8765
ROOM_URL = f"ws://{SERVER_IP}:{PORT}"

# ID único de este cliente (podés poner tu nombre)
PLAYER_ID = "Jugador_" + str(int(time.time()) % 100000)

# ----------------- CÁMARA: Arcade 2.x/3.x -----------------
try:
    # Arcade 3.x
    from arcade.camera import Camera2D
    USE_CAMERA2D = True
except Exception:
    USE_CAMERA2D = False

# ----------------- COLAS RED -----------------
recv_queue = queue.Queue()
send_queue = queue.Queue()

# ----------------- INPUT -----------------
keys = {"up": False, "down": False, "left": False, "right": False}


class Game(arcade.Window):
    def __init__(self):
        super().__init__(WIDTH, HEIGHT, "Arcade LAN - Cliente")
        arcade.set_background_color(arcade.color.DARK_SLATE_GRAY)

        # Mapa de jugadores y lista de sprites para dibujar compatible 2.x/3.x
        self.players = {}                  # pid -> arcade.Sprite
        self.sprite_list = arcade.SpriteList()  # <- clave: dibujamos esta lista
        self.my_id = PLAYER_ID
        self.net_status = "Conectando..."
        self.net_last_msg_time = time.time()

        # Cámara compatible 2.x/3.x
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
        self.ensure_player(self.my_id)

    def ensure_player(self, pid):
        if pid not in self.players:
            color = arcade.color.AZURE if pid == self.my_id else arcade.color.ORANGE
            sp = arcade.SpriteSolidColor(24, 24, color)
            sp.center_x, sp.center_y = 100, 100
            self.players[pid] = sp
            self.sprite_list.append(sp)  # <- agregar a la lista dibujable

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
    def on_update(self, delta_time: float):
        # Recibir estado del servidor
        try:
            while True:
                state = recv_queue.get_nowait()
                self.net_last_msg_time = time.time()

                if state.get("type") == "net_status":
                    self.net_status = state.get("msg", "")
                    continue

                if state.get("type") == "state":
                    # Actualizar/crear sprites
                    for pid, p in state.get("players", {}).items():
                        self.ensure_player(pid)
                        sp = self.players[pid]
                        sp.center_x = p["x"]
                        sp.center_y = p["y"]

                    # Quitar desconectados
                    to_remove = [pid for pid in list(self.players.keys()) if pid not in state["players"]]
                    for pid in to_remove:
                        sp = self.players.pop(pid, None)
                        if sp in self.sprite_list:
                            self.sprite_list.remove(sp)
        except queue.Empty:
            pass

        # Cámara sigue a mi jugador
        me = self.players.get(self.my_id)
        if me:
            if USE_CAMERA2D:
                # Camera2D usa centro
                self.camera.position = (me.center_x, me.center_y)
            else:
                # Camera clásica usa desplazamiento
                self.camera.move_to((me.center_x - WIDTH // 2, me.center_y - HEIGHT // 2), 0.2)

        # Enviar inputs
        send_queue.put({
            "type": "input",
            "keys": {k: 1 if v else 0 for k, v in keys.items()}
        })

        # Aviso si no hay estado
        if time.time() - self.net_last_msg_time > 2.0:
            self.net_status = "Sin datos del servidor..."

    # ---------- Draw ----------
    def on_draw(self):
        self.clear()
        self.cam_use()

        # Mapa placeholder (grilla)
        for x in range(-2000, 2001, 64):
            arcade.draw_line(x, -2000, x, 2000, arcade.color.GRAY)
        for y in range(-2000, 2001, 64):
            arcade.draw_line(-2000, y, 2000, y, arcade.color.GRAY)

        # Dibujar todos los jugadores de una
        self.sprite_list.draw()

        # HUD fuera de cámara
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
