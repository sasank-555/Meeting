from multiprocessing import Process
from captioning import main as caption_main


from sst_stream import run as run_sst
from summarizer import start_summarizer, summary_queue
from sst_stream import stop_event
import threading
import time
from websocketServer import start_websocket_server


if __name__ == "__main__":
    p = Process(target=caption_main, daemon=True)
    p.start()
    start_summarizer()
    start_websocket_server()
    sst_thread = threading.Thread(target=run_sst, daemon=True)
    sst_thread.start()
    try:
        while sst_thread.is_alive():
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nShutting down...")
        stop_event.set()
        time.sleep(1)