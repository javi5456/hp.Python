# server.py
import asyncio, json, time
import websockets

TICK_RATE = 20            # 20 updates por segundo
PORT = 8765

players = {}              # id -> {"x": float, "y": float, "vx": float, "vy": float}
connections = {}          # websocket -> id

SPEED = 200               # pixeles/seg

async def handle_client(ws, path):
    try:
        # Espera mensaje de "hello": {"type":"hello","id":"Javi"}
        hello = json.loads(await ws.recv())
        assert hello.get("type") == "hello" and "id" in hello
        pid = hello["id"]
        connections[ws] = pid
        # Spawn simple (podés randomizar)
        players[pid] = {"x": 100.0, "y": 100.0, "vx": 0.0, "vy": 0.0}
        print(f"[+] {pid} conectado")

        # Loop de recepción de inputs del cliente
        async for message in ws:
            try:
                data = json.loads(message)
                if data.get("type") == "input":
                    # data: {"type":"input","keys":{"up":0/1,"down":0/1,"left":0/1,"right":0/1}}
                    keys = data.get("keys", {})
                    dx = (1 if keys.get("right") else 0) - (1 if keys.get("left") else 0)
                    dy = (1 if keys.get("down") else 0) - (1 if keys.get("up") else 0)
                    # Normalizamos diagonal
                    if dx and dy:
                        inv = 1.41421356237
                        vx = (dx * SPEED) / inv
                        vy = (dy * SPEED) / inv
                    else:
                        vx = dx * SPEED
                        vy = dy * SPEED
                    players[pid]["vx"] = vx
                    players[pid]["vy"] = vy
            except Exception as e:
                print("Error parsing:", e)
    except Exception as e:
        print("Handshake/recv error:", e)
    finally:
        # cleanup
        pid = connections.pop(ws, None)
        if pid and pid in players:
            players.pop(pid, None)
            print(f"[-] {pid} desconectado")

async def tick():
    last = time.perf_counter()
    while True:
        now = time.perf_counter()
        dt = now - last
        # Actualizamos posiciones
        for pid, p in list(players.items()):
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
        last = now

        # Broadcast del estado a todos los clientes
        if connections:
            state = {"type": "state", "players": players}
            msg = json.dumps(state)
            await asyncio.gather(*[ws.send(msg) for ws in list(connections.keys())], return_exceptions=True)

        await asyncio.sleep(1.0 / TICK_RATE)

async def main():
    async with websockets.serve(handle_client, "0.0.0.0", PORT):
        print(f"Servidor listo en 0.0.0.0:{PORT}")
        await tick()

if __name__ == "__main__":
    asyncio.run(main())
