from langgraph.graph import StateGraph
from langgraph.checkpoint.memory import InMemorySaver
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai  import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from meeting_state import MeetingState
from config import GEMINI_API_KEY,OPENROUTER_API_KEY

from system_prompt import SYSTEM_PROMPT

# llm = ChatGoogleGenerativeAI(
#     model="gemini-2.5-flash",
#     google_api_key=GEMINI_API_KEY,
#     temperature=0.2,
# )
llm = ChatOpenAI(
    model="openai/gpt-4o-mini", 
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)
structured_llm = llm.with_structured_output(
    MeetingState,
    method="function_calling",
)


def update_meeting_state(state: MeetingState) -> MeetingState:
    transcript = state.transcript
    if not transcript:
        return state
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(
            content=f"""
                    Previous meeting state:
                    {state.model_dump_json()}

                    New transcript:
                    {transcript}
                    """
        ),
    ]

    result = structured_llm.invoke(messages)
    result.transcript = ""
    return result



def build_graph():
    builder = StateGraph(MeetingState)

    builder.add_node("update", update_meeting_state)

    builder.set_entry_point("update")
    builder.set_finish_point("update")

    memory = InMemorySaver()

    graph = builder.compile(checkpointer=memory)
    return graph
