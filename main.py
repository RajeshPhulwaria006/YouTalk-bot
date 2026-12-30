import uuid

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from chatbot_langgraph.graph.state import normalize_thread_id
from chatbot_langgraph.workflow import create_sqlite_chatbot


@st.cache_resource
def get_runtime():
    """Initialize and cache the graph runtime once per Streamlit process."""
    return create_sqlite_chatbot()


chatbot, _checkpointer, initial_threads = get_runtime()


def generate_thread_id() -> str:
    return str(uuid.uuid4())


def reset_chat() -> None:
    thread_id = generate_thread_id()
    st.session_state["thread_id"] = thread_id
    add_thread(thread_id)
    st.session_state["message_history"] = []


def add_thread(thread_id: str) -> None:
    normalized = normalize_thread_id(thread_id)
    if normalized not in st.session_state["chat_threads"]:
        st.session_state["chat_threads"].append(normalized)


def load_conversation(thread_id: str):
    normalized = normalize_thread_id(thread_id)
    state = chatbot.get_state(config={"configurable": {"thread_id": normalized}})
    # Check if messages key exists in state values, return empty list if not
    return state.values.get("messages", [])


if "message_history" not in st.session_state:
    st.session_state["message_history"] = []

if "thread_id" not in st.session_state:
    st.session_state["thread_id"] = generate_thread_id()
else:
    st.session_state["thread_id"] = normalize_thread_id(st.session_state["thread_id"])

if "chat_threads" not in st.session_state:
    st.session_state["chat_threads"] = [normalize_thread_id(t) for t in initial_threads]

add_thread(st.session_state["thread_id"])

st.sidebar.title("LangGraph Chatbot")

if st.sidebar.button("New Chat"):
    reset_chat()

st.sidebar.header("My Conversations")

for thread_id in st.session_state["chat_threads"][::-1]:
    if st.sidebar.button(str(thread_id)):
        normalized_id = normalize_thread_id(thread_id)
        st.session_state["thread_id"] = normalized_id
        messages = load_conversation(normalized_id)

        temp_messages = []

        for msg in messages:
            if isinstance(msg, HumanMessage):
                role = "user"
            else:
                role = "assistant"
            temp_messages.append({"role": role, "content": msg.content})

        st.session_state["message_history"] = temp_messages


# loading the conversation history
for message in st.session_state["message_history"]:
    with st.chat_message(message["role"]):
        st.text(message["content"])

user_input = st.chat_input("Type here")

if not user_input and st.session_state["message_history"] == []:
    st.title("Welcome!", text_alignment="center", width="stretch")
    st.title("How can i assist you today?", text_alignment="center")

if user_input:
    # first add the message to message_history
    st.session_state["message_history"].append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.text(user_input)

    config = {"configurable": {"thread_id": normalize_thread_id(st.session_state["thread_id"])}}

    with st.chat_message("assistant"):

        def ai_only_stream():
            for message_chunk, _metadata in chatbot.stream(
                {"messages": [HumanMessage(content=user_input)]},
                config=config,
                stream_mode="messages",
            ):
                if isinstance(message_chunk, AIMessage) and message_chunk.content:
                    yield message_chunk.content

        ai_message = st.write_stream(ai_only_stream())

    st.session_state["message_history"].append({"role": "assistant", "content": ai_message})
