import os
import sqlite3
import pandas as pd
import streamlit as st
from google import genai

# --------------------------------------------------
# DATABASE SETUP
# --------------------------------------------------
DB_NAME = "tasks.db"

def init_db():
    """Create tasks table if it does not exist."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_title TEXT NOT NULL,
                category TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                ai_advice TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

def add_task(title: str, category: str, advice: str):
    """Insert a new task into the database."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO tasks (task_title, category, status, ai_advice)
            VALUES (?, ?, 'Pending', ?)
        """, (title, category, advice))
        conn.commit()

def toggle_task_status(task_id: int, current_status: str):
    """Toggle status between Pending and Done."""
    new_status = "Done" if current_status == "Pending" else "Pending"
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE tasks SET status = ? WHERE id = ?", (new_status, task_id))
        conn.commit()

def delete_task(task_id: int):
    """Delete a task by ID."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()

def fetch_all_tasks():
    """Fetch all tasks as a pandas DataFrame."""
    with sqlite3.connect(DB_NAME) as conn:
        df = pd.read_sql_query(
            "SELECT id, task_title, category, status, ai_advice, created_at FROM tasks ORDER BY id DESC",
            conn
        )
    return df

def fetch_pending_tasks():
    """Fetch pending tasks for batch strategy generation."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, task_title, category, ai_advice FROM tasks WHERE status = 'Pending' ORDER BY id ASC")
        rows = cursor.fetchall()
    return rows

# --------------------------------------------------
# GEMINI API INTEGRATION
# --------------------------------------------------
def get_gemini_api_key():
    """Retrieve Gemini API key from environment variable or Streamlit secrets."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        try:
            key = st.secrets.get("GEMINI_API_KEY")
        except Exception:
            key = None
    return key

def get_gemini_client():
    """Initialize and return google-genai Client if key exists."""
    key = get_gemini_api_key()
    if not key:
        return None
    try:
        return genai.Client(api_key=key)
    except Exception:
        return None

def generate_task_advice(client, task_title: str, category: str) -> str:
    """Generate a concise, 2-sentence actionable execution tip using gemini-2.5-flash."""
    if not client:
        return "API key missing. Add GEMINI_API_KEY to Replit Secrets to get AI advice."
    try:
        prompt = (
            f"You are an expert productivity coach. Provide a concise, exactly 2-sentence actionable execution tip "
            f"for completing the following task efficiently:\n"
            f"Task: {task_title}\n"
            f"Category: {category}"
        )
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        return response.text.strip() if response and response.text else "Break this task into smaller steps and start with the most direct initial action."
    except Exception as e:
        return f"Could not generate AI advice ({str(e)}). Focus on setting clear priority steps."

def generate_focus_strategy(client, pending_tasks) -> str:
    """Batch prompt Gemini to generate a daily focus and prioritization plan."""
    if not client:
        return "API key missing. Please configure GEMINI_API_KEY to generate a focus strategy."
    if not pending_tasks:
        return "No pending tasks found in your task list. Excellent work!"
    try:
        task_items = "\n".join([f"- [ID #{t[0]}] {t[1]} (Category: {t[2]})" for t in pending_tasks])
        prompt = (
            f"You are a master productivity coach. Analyze the following list of pending tasks and "
            f"create an actionable, step-by-step daily prioritization plan and focus strategy to execute them efficiently.\n\n"
            f"Pending Tasks:\n{task_items}\n\n"
            f"Structure your strategy with clear priority groupings (High Priority, Quick Wins, Deep Work) and practical focus tips."
        )
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        return response.text.strip() if response and response.text else "Prioritize high-impact tasks first and focus on single-tasking."
    except Exception as e:
        return f"Error generating daily focus strategy: {str(e)}"

# --------------------------------------------------
# STREAMLIT UI SETUP
# --------------------------------------------------
st.set_page_config(
    page_title="AI-Powered Smart Task & Focus Assistant",
    page_icon="⚡",
    layout="wide"
)

# Initialize database on app startup
init_db()

# Page Title & Subheader
st.title("⚡ AI-Powered Smart Task & Focus Assistant")
st.write("Organize your workflow, receive AI execution tips, and generate smart daily focus strategies.")

# Sidebar Configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # Replit Secrets Expander
    with st.expander("🔑 How to Add Your Gemini API Key", expanded=True):
        st.write("1. Click the \"Tools\" (wrench) menu in Replit and open \"Secrets\".")
        st.write("2. Set key as GEMINI_API_KEY and value as your Gemini API Key.")
        st.write("3. Click \"Add Secret\" and restart the app.")
    
    api_key = get_gemini_api_key()
    if api_key:
        st.success("🟢 GEMINI_API_KEY Detected")
    else:
        st.warning("⚠️ GEMINI_API_KEY is not configured. Please add your API key to Replit Secrets.")

# Get Gemini Client
client = get_gemini_client()

# Display API key missing warning on main page if missing
if not api_key:
    st.warning("⚠️ GEMINI_API_KEY is missing or not configured. AI advice and strategy generation will be disabled until you add GEMINI_API_KEY in Replit Secrets.")

# Fetch Task Data for Metrics
all_tasks_df = fetch_all_tasks()
total_tasks = len(all_tasks_df)
pending_tasks_count = len(all_tasks_df[all_tasks_df["status"] == "Pending"]) if not all_tasks_df.empty else 0
completed_tasks_count = len(all_tasks_df[all_tasks_df["status"] == "Done"]) if not all_tasks_df.empty else 0

# Dashboard Metrics
col_m1, col_m2, col_m3 = st.columns(3)
with col_m1:
    st.metric(label="Total Tasks", value=total_tasks)
with col_m2:
    st.metric(label="Pending Tasks", value=pending_tasks_count)
with col_m3:
    st.metric(label="Completed Tasks", value=completed_tasks_count)

st.divider()

# --------------------------------------------------
# A. SMART TASK LOGGER
# --------------------------------------------------
st.subheader("📝 Smart Task Logger")
with st.form(key="add_task_form", clear_on_submit=True):
    col_input1, col_input2 = st.columns([3, 1])
    with col_input1:
        task_title = st.text_input("Task Description", placeholder="e.g., Prepare quarterly presentation deck")
    with col_input2:
        category = st.selectbox("Category", ["Work", "Personal", "Study", "Health", "Finance", "Other"])
    
    submit_button = st.form_submit_button("Add Task & Generate AI Advice")

if submit_button:
    if not task_title.strip():
        st.error("Please enter a valid task description.")
    else:
        with st.spinner("Analyzing task and generating 2-sentence AI execution tip..."):
            advice = generate_task_advice(client, task_title.strip(), category)
            add_task(task_title.strip(), category, advice)
        st.success(f"Task successfully added with AI Advice!")
        st.rerun()

st.divider()

# --------------------------------------------------
# B. INTERACTIVE DATABASE DASHBOARD (CRUD)
# --------------------------------------------------
st.subheader("📋 Task Dashboard & Management")

if all_tasks_df.empty:
    st.info("No tasks recorded yet. Use the Smart Task Logger above to add your first task!")
else:
    # Tab views for task cards vs table view
    tab_list, tab_table = st.tabs(["🗂️ Task Cards (Interactive)", "📊 Database Table View"])
    
    with tab_list:
        filter_status = st.radio("Filter Status", ["All", "Pending", "Done"], horizontal=True)
        
        filtered_df = all_tasks_df.copy()
        if filter_status != "All":
            filtered_df = filtered_df[filtered_df["status"] == filter_status]
        
        if filtered_df.empty:
            st.write(f"No tasks found for filter: **{filter_status}**")
        else:
            for _, row in filtered_df.iterrows():
                task_id = int(row["id"])
                title = row["task_title"]
                cat = row["category"]
                status = row["status"]
                advice = row["ai_advice"]
                created = row["created_at"]
                
                with st.container():
                    c_info, c_action1, c_action2 = st.columns([4, 1, 1])
                    with c_info:
                        status_badge = "🟢 Done" if status == "Done" else "⏳ Pending"
                        st.markdown(f"**{title}** &nbsp; `{cat}` &nbsp; *({status_badge})*")
                        if advice:
                            st.caption(f"💡 **AI Tip:** {advice}")
                        st.caption(f"Created at: {created}")
                    
                    with c_action1:
                        toggle_label = "Mark Pending" if status == "Done" else "Mark Done"
                        if st.button(toggle_label, key=f"toggle_{task_id}"):
                            toggle_task_status(task_id, status)
                            st.rerun()
                    
                    with c_action2:
                        if st.button("Delete", key=f"del_{task_id}"):
                            delete_task(task_id)
                            st.rerun()
                st.divider()

    with tab_table:
        st.dataframe(all_tasks_df, use_container_width=True)

# --------------------------------------------------
# C. AI DAILY STRATEGY GENERATOR
# --------------------------------------------------
st.subheader("🎯 AI Focus Strategy Generator")
st.write("Click below to send all active **Pending** tasks to Gemini for a consolidated daily prioritization and execution strategy.")

if st.button("🤖 Generate AI Focus Strategy"):
    pending_list = fetch_pending_tasks()
    if not pending_list:
        st.info("You currently have no pending tasks! Enjoy your break or add new tasks above.")
    elif not api_key:
        st.warning("⚠️ GEMINI_API_KEY is not configured. Please add your key to Replit Secrets to generate a strategy.")
    else:
        with st.spinner("Gemini is analyzing your pending tasks and crafting a custom focus plan..."):
            strategy = generate_focus_strategy(client, pending_list)
            st.markdown("### 📌 Your Custom AI Daily Focus Plan")
            st.info(strategy)
