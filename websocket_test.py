from websocketServer import start_websocket_server
from shared_queue import summary_queue
from meeting_state import MeetingState
import json
import time

start_websocket_server()

print("🚀 Manual test started. Type messages.\n")

while True:
    text = input("Enter summary: ")

    state = MeetingState(summary=text)

    summary_queue.put(json.dumps(state.model_dump()))

    time.sleep(0.1)
