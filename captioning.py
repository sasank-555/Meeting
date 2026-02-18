import pyaudio
import websocket
import json
import threading
import time
from urllib.parse import urlencode
from datetime import datetime

from websocket_server import WebsocketServer
from shared_queue import transcript_queue, summary_queue

from config import *

CONNECTION_PARAMS = {
    "sample_rate": 16000,
    "format_turns": True,
    "end_of_turn_confidence_threshold": 0.5,
    "min_end_of_turn_silence_when_confident": 400,
    "max_turn_silence": 1500,
}
# Global variables
audio = None
stream = None
stop_event = threading.Event()
current_caption = ""
caption_history = []

# WebSocket server globals
_ws_server = None
_ws_clients = []
_ws_lock = threading.Lock()
_WS_PORT = 8767  # choose a different port if 8766 already used


def _ws_new_client(client, server):
    print(f"WS Client connected: {client['id']}")
    with _ws_lock:
        _ws_clients.append(client)


def _ws_client_left(client, server):
    print(f"WS Client disconnected: {client['id']}")
    with _ws_lock:
        if client in _ws_clients:
            _ws_clients.remove(client)


def start_caption_ws(port=_WS_PORT):
    global _ws_server
    if _ws_server:
        return _ws_server

    _ws_server = WebsocketServer(host="0.0.0.0", port=port)
    _ws_server.set_fn_new_client(_ws_new_client)
    _ws_server.set_fn_client_left(_ws_client_left)

    threading.Thread(target=_ws_server.run_forever, daemon=True).start()
    print(f"Caption WebSocket server started on ws://0.0.0.0:{port}")
    return _ws_server


def send_caption_to_ws(payload: dict):
    """Send a JSON payload to all connected WS clients."""
    if not _ws_server:
        return
    message = json.dumps(payload)
    with _ws_lock:
        for client in list(_ws_clients):
            try:
                _ws_server.send_message(client, message)
            except Exception as e:
                print("Error sending caption to client:", e)


class CaptionDisplay:
    def __init__(self, max_lines=3, max_chars_per_line=50):
        self.max_lines = max_lines
        self.max_chars_per_line = max_chars_per_line
        self.current_partial = ""
        self.finalized_lines = []

    def update_partial(self, text):
        """Update the current partial caption"""
        self.current_partial = text
        self.display_captions()
        # Broadcast partial caption to websocket clients
        send_caption_to_ws({"type": "partial", "text": text, "timestamp": datetime.now().isoformat()})

    def finalize_caption(self, text):
        """Add a finalized caption line"""
        # Split long captions into multiple lines
        lines = self.split_caption(text)
        self.finalized_lines.extend(lines)

        # Keep only recent lines
        if len(self.finalized_lines) > self.max_lines - 1:
            self.finalized_lines = self.finalized_lines[-(self.max_lines - 1):]

        self.current_partial = ""
        self.display_captions()

        # Broadcast final caption and push to transcript queue (backend)
        payload = {"type": "final", "text": text, "timestamp": datetime.now().isoformat()}
        send_caption_to_ws(payload)
        try:
            transcript_queue.put_nowait(text)
        except Exception:
            # non-blocking: ignore if queue full
            pass

        caption_history.append({
            "timestamp": datetime.now().isoformat(),
            "text": text,
            "type": "final"
        })

    def split_caption(self, text):
        """Split long text into caption-appropriate lines"""
        words = text.split()
        lines = []
        current_line = ""

        for word in words:
            if len(current_line + " " + word) <= self.max_chars_per_line:
                current_line += (" " + word) if current_line else word
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word

        if current_line:
            lines.append(current_line)

        return lines

    def display_captions(self):
        """Display the current caption state"""
        print("\033[2J\033[H", end="")  # Clear screen and move cursor to top

        print("=" * 60)
        print("LIVE CAPTIONS")
        print("=" * 60)

        # Show finalized lines
        for line in self.finalized_lines:
            print(f"  {line}")

        # Show current partial with visual indicator
        if self.current_partial:
            partial_lines = self.split_caption(self.current_partial)
            for line in partial_lines:
                print(f"  {line} ●")  # Dot indicates live/partial

        print("\n" + "=" * 60)
        print("Press Ctrl+C to stop")


# Initialize caption display
caption_display = CaptionDisplay()


def on_open(ws):
    """WebSocket connection opened (external API)"""
    print("Live captioning started...")

    def stream_audio():
        global stream
        while not stop_event.is_set():
            try:
                audio_data = stream.read(FRAMES_PER_BUFFER, exception_on_overflow=False)
                ws.send(audio_data, websocket.ABNF.OPCODE_BINARY)
            except Exception as e:
                if not stop_event.is_set():
                    print(f"Audio streaming error: {e}")
                break

    audio_thread = threading.Thread(target=stream_audio)
    audio_thread.daemon = True
    audio_thread.start()


def on_message(ws, message):
    """Handle streaming transcription messages"""
    try:
        data = json.loads(message)
        msg_type = data.get("type")

        if msg_type == "Begin":
            session_id = data.get("id", "N/A")
            print(f"Caption session started: {session_id}")
            time.sleep(1)  # Brief pause before starting captions

        elif msg_type == "Turn":
            end_of_turn = data.get("end_of_turn", False)
            turn_is_formatted = data.get("turn_is_formatted", False)
            transcript = data.get("transcript", "")

            # Show partial captions for immediate feedback
            if not end_of_turn and transcript:
                caption_display.update_partial(transcript)

            # Show final formatted captions
            elif end_of_turn and turn_is_formatted and transcript:
                caption_display.finalize_caption(transcript)

        elif msg_type == "Termination":
            duration = data.get("audio_duration_seconds", 0)
            print(f"\nCaptioning session ended. Duration: {duration}s")
            save_caption_history()

        elif msg_type == "Error":
            error_msg = data.get("error", "Unknown error")
            print(f"\nCaptioning error: {error_msg}")

    except json.JSONDecodeError as e:
        print(f"Message decode error: {e}")
    except Exception as e:
        print(f"Message handling error: {e}")


def save_caption_history():
    """Save caption history to file"""
    if not caption_history:
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"captions_{timestamp}.txt"

    try:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("LIVE CAPTION TRANSCRIPT\n")
            f.write("=" * 50 + "\n\n")

            for caption in caption_history:
                time_str = datetime.fromisoformat(caption["timestamp"]).strftime("%H:%M:%S")
                f.write(f"[{time_str}] {caption['text']}\n")

        print(f"Captions saved to: {filename}")
    except Exception as e:
        print(f"Error saving captions: {e}")


def on_error(ws, error):
    """WebSocket error handler"""
    print(f"WebSocket error: {error}")
    stop_event.set()


def on_close(ws, close_status_code, close_msg):
    """WebSocket closed handler"""
    print(f"\nConnection closed: {close_status_code} - {close_msg}")
    cleanup_audio()


def cleanup_audio():
    """Clean up audio resources"""
    global stream, audio
    stop_event.set()

    if stream:
        if stream.is_active():
            stream.stop_stream()
        stream.close()
        stream = None

    if audio:
        audio.terminate()
        audio = None


def main():
    """Main captioning function"""
    global audio, stream

    # Start local caption WebSocket server (for frontends/backend)
    start_caption_ws(_WS_PORT)

    # Initialize audio
    audio = pyaudio.PyAudio()

    try:
        stream = audio.open(
            input=True,
            frames_per_buffer=FRAMES_PER_BUFFER,
            channels=CHANNELS,
            format=FORMAT,
            rate=SAMPLE_RATE,
        )

        # Create WebSocket connection to external transcription API
        ws_app = websocket.WebSocketApp(
            API_ENDPOINT,
            header={"Authorization": API_KEY},
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )

        # Run in separate thread
        ws_thread = threading.Thread(target=ws_app.run_forever)
        ws_thread.daemon = True
        ws_thread.start()

        # Keep main thread alive
        try:
            while ws_thread.is_alive():
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\nStopping live captions...")
            stop_event.set()

            # Send termination message
            if ws_app and ws_app.sock and ws_app.sock.connected:
                terminate_msg = {"type": "Terminate"}
                ws_app.send(json.dumps(terminate_msg))
                time.sleep(1)

            ws_app.close()
            ws_thread.join(timeout=2.0)

    except Exception as e:
        print(f"Error initializing audio: {e}")

    finally:
        cleanup_audio()


if __name__ == "__main__":
    main()