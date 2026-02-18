from websocket_server import WebsocketServer
import threading
import queue
import json

from shared_queue import summary_queue
from sst_stream import stop_event


clients = []


# 🔥 When client connects
def new_client(client, server):
    print(f"✅ Client connected: {client['id']}")
    clients.append(client)


# 🔥 When client disconnects
def client_left(client, server):
    print(f"❌ Client disconnected: {client['id']}")
    if client in clients:
        clients.remove(client)


# 🔥 Broadcast loop
def broadcaster(server):
    print("📡 Broadcaster thread started")

    while not stop_event.is_set():
        try:
            message = summary_queue.get(timeout=0.5)

            # ensure string
            if isinstance(message, dict):
                message = json.dumps(message)

            print("📤 Broadcasting:", message)

            # send to all clients
            for client in list(clients):
                try:
                    server.send_message(client, message)
                except Exception as e:
                    print("⚠️ Error sending:", e)

        except queue.Empty:
            continue

    print("🛑 Broadcaster stopped")


# 🔥 Start server
def start_websocket_server():
    server = WebsocketServer(host="0.0.0.0", port=8766)

    server.set_fn_new_client(new_client)
    server.set_fn_client_left(client_left)

    # start broadcaster thread
    threading.Thread(
        target=broadcaster,
        args=(server,),
        daemon=True
    ).start()

    # start server in thread
    threading.Thread(
        target=server.run_forever,
        daemon=True
    ).start()

    print("🚀 Simple WebSocket server started on ws://localhost:8766")

    return server
