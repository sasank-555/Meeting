from meeting_graph import build_graph
from meeting_state import MeetingState


# 🔥 helper: always return Pydantic
def run_graph(graph, state, config):
    result = graph.invoke(state, config=config)

    # LangGraph returns dict when using checkpointer
    if isinstance(result, dict):
        return MeetingState(**result)

    return result


def update_state(state, transcript):
    """Version-safe state update"""
    if hasattr(state, "model_copy"):
        return state.model_copy(update={"transcript": transcript})
    else:
        return state.copy(update={"transcript": transcript})


# 🔥 build graph
graph = build_graph()

# 🔥 initial state
state = MeetingState()


# 🔥 simulate meeting
transcripts = [
    "We discussed the backend architecture. John will finish the API by Monday.",
    "The team decided to use PostgreSQL for the database.",
    "Sarah will handle the frontend and complete it by next Friday.",
    "Next meeting is scheduled for March 10.",
    "We still need budget approval from management.",
]


print("\n🚀 Starting Meeting Simulation...\n")


for i, chunk in enumerate(transcripts):
    print(f"\n--- Chunk {i+1} ---")
    print("Transcript:", chunk)

    # update state with transcript
    updated_state = update_state(state, chunk)

    # run graph
    state = run_graph(
        graph,
        updated_state,
        {"configurable": {"thread_id": "test_meeting"}},
    )

    print("\n🧠 Summary:")
    print(state.model_dump_json())

    print("\n----------------------------")


print("\n✅ Simulation Complete\n")
