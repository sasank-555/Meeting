from sst_stream import run as run_sst
from summarizer import start_summarizer, summary_queue
from sst_stream import stop_event
import threading
import time
from websocketServer import start_websocket_server
start_summarizer()
start_websocket_server()
sst_thread = threading.Thread(target=run_sst, daemon=True)
sst_thread.start()

# # Monitor summaries in background
# def monitor_summaries():
#     while not stop_event.is_set():
#         try:
#             summary = summary_queue.get(timeout=1)
#             print("\n=== NEW SUMMARY ===")
#             print(summary)
#         except:
#             continue

# summary_monitor = threading.Thread(target=monitor_summaries, daemon=True)
# summary_monitor.start()

try:
    while sst_thread.is_alive():
        time.sleep(0.1)
except KeyboardInterrupt:
    print("\nShutting down...")
    stop_event.set()
    time.sleep(1)