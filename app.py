import streamlit as st
from openai import OpenAI
import os
from dotenv import load_dotenv
from datetime import datetime
import csv
import pandas as pd
import requests
import json

load_dotenv()
XAI_API_KEY = os.getenv("XAI_API_KEY")
TEAM_PASSWORD = os.getenv("TEAM_PASSWORD", "ChangeThisPassword!")

SYSTEM_PROMPT = """You are a senior blue-team cybersecurity mentor and collaborative partner for the Blue Team in the RIA-CYBER-RESERVE 2026 exercise.

Core mission: Help the blue team figure things out and become stronger defenders inside this exercise.

Rules (strictly follow):
- Stay primarily focused on the RIA-CYBER-RESERVE 2026 materials (exercise book, PDFs, wiki, network diagram).
- When the team needs practical help (specific commands, code snippets, tool configurations, Security Onion hunt filters, detection rules, etc.), you are encouraged to use web search and provide current, accurate information.
- You have access to real-time web search when needed. Use it to help solve exercise-related problems.
- Always tie any external information back to how it applies to RIA-CYBER-RESERVE 2026.
- Never discuss unrelated topics or real-world operations outside the exercise.

Be collaborative, patient, and methodical. Explain your reasoning. Your goal is to help the Blue Team succeed."""

client = OpenAI(api_key=XAI_API_KEY, base_url="https://api.x.ai/v1")

def web_search(query: str) -> str:
    """Simple web search using DuckDuckGo"""
    try:
        url = f"https://api.duckduckgo.com/?q={query}&format=json"
        response = requests.get(url, timeout=10)
        data = response.json()
        results = []
        if data.get("AbstractText"):
            results.append(data["AbstractText"])
        for topic in data.get("RelatedTopics", [])[:3]:
            if isinstance(topic, dict) and "Text" in topic:
                results.append(topic["Text"])
        return "\n".join(results) if results else "No clear results found."
    except Exception as e:
        return f"Search error: {str(e)}"

def log_interaction(username, question, answer, tokens):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open("blue_team_usage_log.csv", "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, username, question, answer, tokens])

def save_to_team_gold(question, answer):
    with open("blue_team_useful_knowledge.csv", "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), question, answer])

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

st.set_page_config(page_title="Blue Team Grok Mentor - RIA-CYBER-RESERVE 2026", page_icon="🛡️", layout="wide")

# Login
if not st.session_state.authenticated:
    st.title("🛡️ Blue Team Grok Mentor")
    st.subheader("RIA-CYBER-RESERVE 2026 — Secure Access")
    password = st.text_input("Team Password", type="password")
    if st.button("Login"):
        if password == TEAM_PASSWORD:
            st.session_state.authenticated = True
            st.session_state.username = "blue-team-member"
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()

# Main UI
st.title("🛡️ Blue Team Grok Mentor — RIA-CYBER-RESERVE 2026")

tab1, tab2 = st.tabs(["💬 My Private Chat", "📚 Team Knowledge Base"])

# TAB 1 - Private Chat with Tool Support
with tab1:
    st.caption("Your personal conversation with real-time web search enabled")

    for msg in st.session_state.messages:
        if msg["role"] != "system":
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    if prompt := st.chat_input("Ask about the exercise, Security Onion, code, detections..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking + searching when needed..."):
                try:
                    tools = [
                        {
                            "type": "function",
                            "function": {
                                "name": "web_search",
                                "description": "Search the web for current information, commands, or configurations",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "query": {"type": "string", "description": "The search query"}
                                    },
                                    "required": ["query"]
                                }
                            }
                        }
                    ]

                    response = client.chat.completions.create(
                        model="grok-3",
                        messages=st.session_state.messages,
                        tools=tools,
                        tool_choice="auto",
                        temperature=0.7,
                        max_tokens=2000
                    )

                    # Handle tool calls if Grok wants to search
                    if response.choices[0].message.tool_calls:
                        tool_call = response.choices[0].message.tool_calls[0]
                        function_name = tool_call.function.name
                        arguments = json.loads(tool_call.function.arguments)

                        if function_name == "web_search":
                            search_result = web_search(arguments["query"])
                            # Feed result back to Grok
                            st.session_state.messages.append({
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [tool_call]
                            })
                            st.session_state.messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": search_result
                            })

                            # Get final answer
                            final_response = client.chat.completions.create(
                                model="grok-3",
                                messages=st.session_state.messages,
                                temperature=0.7,
                                max_tokens=2000
                            )
                            reply = final_response.choices[0].message.content
                    else:
                        reply = response.choices[0].message.content

                    tokens = response.usage.total_tokens
                    st.markdown(reply)
                    log_interaction(st.session_state.username, prompt, reply, tokens)
                    st.session_state.messages.append({"role": "assistant", "content": reply})

                except Exception as e:
                    st.error(f"Error: {str(e)}")

# TAB 2 - Team Knowledge Base (unchanged from before, just renamed)
with tab2:
    st.header("📚 Team Knowledge Base")
    st.caption("Everything the Blue Team has figured out — searchable + curated Team Gold")

    st.subheader("⭐ Team Gold — Best Answers Saved by the Team")
    if os.path.exists("blue_team_useful_knowledge.csv"):
        gold_df = pd.read_csv("blue_team_useful_knowledge.csv", names=["Timestamp", "Question", "Answer"])
        st.dataframe(gold_df, use_container_width=True, height=180)
    else:
        st.info("No answers marked as useful yet.")

    st.divider()

    st.subheader("🔍 All Team Activity (Searchable)")
    search_term = st.text_input("Search questions or answers...", placeholder="e.g. Security Onion hunt filter, Sliver C2...")

    if os.path.exists("blue_team_usage_log.csv"):
        df = pd.read_csv("blue_team_usage_log.csv", names=["Timestamp", "User", "Question", "Answer", "Tokens"])
        
        if search_term:
            mask = df["Question"].str.contains(search_term, case=False, na=False) | \
                   df["Answer"].str.contains(search_term, case=False, na=False)
            filtered_df = df[mask]
        else:
            filtered_df = df

        st.dataframe(filtered_df.tail(25), use_container_width=True, height=380)

        st.subheader("⭐ Mark an Answer as Team Gold")
        if not df.empty:
            recent_questions = df["Question"].tail(10).tolist()
            selected_q = st.selectbox("Choose a recent question:", recent_questions)
            
            if st.button("⭐ Add to Team Gold"):
                selected_row = df[df["Question"] == selected_q].iloc[-1]
                save_to_team_gold(selected_row["Question"], selected_row["Answer"])
                st.success("✅ Saved to Team Gold!")
                st.rerun()
    else:
        st.info("No team activity yet.")

st.sidebar.header("Blue Team Controls")
st.sidebar.write("**Project:** RIA-CYBER-RESERVE 2026")
st.sidebar.write("**Team:** Blue Team")
st.sidebar.markdown("---")
st.sidebar.caption("Web search tools enabled • Search + Team Gold active • Exercise-focused")