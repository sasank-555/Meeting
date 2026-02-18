import threading
import queue

from sst_stream import stop_event
from shared_queue import transcript_queue, summary_queue

from meeting_graph import build_graph
from meeting_state import MeetingState


graph = build_graph()

state = MeetingState()


def run_graph(graph, state, config):
    result = graph.invoke(state, config=config)

    if isinstance(result, dict):
        return MeetingState(**result)

    return result


def update_state(state, transcript):
    """Version-safe state update"""
    if hasattr(state, "model_copy"):
        return state.model_copy(update={"transcript": transcript})
    else:
        return state.copy(update={"transcript": transcript})
current_state = MeetingState()


def summarize_worker():
    global current_state

    print("LangGraph meeting assistant started...")

    while not stop_event.is_set():
        try:
            transcript = transcript_queue.get(timeout=1).strip()
            if not transcript:
                print("Here")
                continue
            updated_state = update_state(current_state, transcript)

            # run graph
            print("State Changed!")
            current_state = run_graph(
                graph,
                updated_state,
                {"configurable": {"thread_id": "main_meeting_v4"}},
            )
            summary_queue.put(current_state.model_dump_json(), timeout=1)

        except queue.Empty:
            # print("Empty Queue accesed")
            continue
        except Exception as e:
            print("Error in worker:", e)


def start_summarizer():
    thread = threading.Thread(target=summarize_worker, daemon=True)
    thread.start()
    return thread
