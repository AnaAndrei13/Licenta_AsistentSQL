import streamlit as st
import os
from datetime import datetime
from config import HISTORY_FILE
from styles import CSS
from history_utils import load_history, save_to_history
from model_utils import load_schemas, load_model, generate_sql
from schema_utils import build_schema_from_tables, parse_sql_file

st.set_page_config(
    page_title="Asistent SQL",
    page_icon="🗄️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(CSS, unsafe_allow_html=True)


# ── Session state ─────────────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []

if "tables" not in st.session_state:
    st.session_state.tables = [{"name": "", "cols": ""}]

if "active_schema" not in st.session_state:
    st.session_state.active_schema = ""

if "active_schema_raw" not in st.session_state:
    st.session_state.active_schema_raw = None

if "active_db_id" not in st.session_state:
    st.session_state.active_db_id = None

if "session_id" not in st.session_state:
    st.session_state.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")


# ── Load resources ────────────────────────────────────────────────────────────

model = None
tokenizer = None
model_loaded = False

try:
    with st.spinner("Se încarcă modelul..."):
        model, tokenizer = load_model()
    model_loaded = True
except Exception as e:
    model_loaded = False
    st.error(f"Eroare la încărcare model: {e}")

spider_schemas, spider_schemas_raw = load_schemas()

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# 🗄️ Generator SQL ")
    if model_loaded:
        st.success("Model incarcat ✓")
    else:
        st.error("Modelul nu a fost incarcat")

    st.markdown("---")

    # Spider DB selector
    if spider_schemas:
        st.markdown("**Selecteaza o baza de date**")
        db_options = ["Custom schema"] + sorted(spider_schemas.keys())
        selected_db = st.selectbox("Database", db_options, label_visibility="collapsed")
        if selected_db != "Custom schema":
            st.session_state.active_schema = spider_schemas[selected_db]
            st.session_state.active_schema_raw = spider_schemas_raw.get(selected_db)
            st.session_state.active_db_id = selected_db
        else:
            st.session_state.active_db_id = None

    st.markdown("---")
    st.markdown("### 💬 Istoricul conversatiilor")

    history = load_history()
    if history:
        history_lines = []
        for item in reversed(history):
            history_lines.append(f"[{item['timestamp']}] Intrebare: {item['question']}")
            history_lines.append(f"SQL: {item['sql']}")
            history_lines.append("")

        st.download_button(
            "⬇️ Descarca istoric",
            data="\n".join(history_lines),
            file_name="istoric_conversatii.txt",
            mime="text/plain",
        )
        if st.button("🗑️ Sterge istoric"):
            if os.path.exists(HISTORY_FILE):
                os.remove(HISTORY_FILE)
            st.session_state.messages = []
            st.rerun()

        for item in history[:15]:
            question = item["question"][:50]
            timestamp = item["timestamp"]

            st.markdown(
                """
                <div style="background:#d4d4e4;border:1px solid #b2b2c2;border-radius:8px;
                            padding:8px 12px;margin-bottom:6px;">
                    <div style="color:#1a1a2e;font-size:13px;font-weight:500;">
                        {question}...
                    </div>
                    <div style="color:#4a4a6a;font-size:11px;margin-top:2px;">
                        {timestamp}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )       
 

col_chat, col_schema = st.columns([3, 2])

# ── Schema panel ──────────────────────────────────────────────────────────────

with col_schema:
    st.markdown("### Schema bazei de date")

    tab_form, tab_upload = st.tabs(["📝 Formular", "📁 Incarca .sql"])

    with tab_form:
        st.markdown("Adauga tabel si coloane:")
        for i, table in enumerate(st.session_state.tables):
            c1, c2, c3 = st.columns([2, 3, 0.5])
            with c1:
                st.session_state.tables[i]["name"] = st.text_input(
                    "Table", value=table["name"], key=f"tn_{i}",
                    placeholder=" clienti", label_visibility="collapsed",
                )
            with c2:
                st.session_state.tables[i]["cols"] = st.text_input(
                    "Columns", value=table["cols"], key=f"tc_{i}",
                    placeholder="id, nume", label_visibility="collapsed",
                )
            with c3:
                if st.button("✕", key=f"del_{i}") and len(st.session_state.tables) > 1:
                    st.session_state.tables.pop(i)
                    st.rerun()

        if st.button("+ Adauga"):
            st.session_state.tables.append({"name": "", "cols": ""})
            st.rerun()

        form_schema = build_schema_from_tables(st.session_state.tables)
        if form_schema:
            st.session_state.active_schema = form_schema
            st.session_state.active_schema_raw = None
            st.session_state.active_db_id = None

    with tab_upload:
        uploaded = st.file_uploader(
            "Încărcați fișierul .sql ",
            type=["sql"],
        )
        if uploaded:
            content = uploaded.read().decode("utf-8")
            parsed = parse_sql_file(content)
            if parsed:
                st.success(f"{len(parsed)} tabel(e) detectat(e):")
                for t in parsed:
                    st.markdown(f'<span class="schema-badge">{t["name"]}</span>',
                                unsafe_allow_html=True)
                upload_schema = build_schema_from_tables(parsed)
                st.session_state.active_schema = upload_schema
                st.session_state.active_schema_raw = None
                st.session_state.active_db_id = None
            else:
                st.warning("Niciun tabel detectat.")

    # Schema preview
    if st.session_state.active_schema:
        with st.expander("Schema trimisă către model", expanded=False):
            st.code(st.session_state.active_schema[:500] + (
                "..." if len(st.session_state.active_schema) > 500 else ""
            ), language=None)
            if st.session_state.active_db_id:
                st.caption(
                    "Schema completă de mai sus e doar pentru preview. "
                    "Modelul primește o schemă construită dinamic per întrebare "
                    "(schema pruning + linking)."
                )

# ── Chat panel ────────────────────────────────────────────────────────────────

with col_chat:
    st.markdown("## Chat")

    chat_container = st.container()

    with chat_container:
        if not st.session_state.messages:
            st.markdown("""
            <div class="empty-state">
                <h1>SQL Generator </h1>
                <p>Pune o întrebare în limbaj natural și primești instructiuni SQL valide.<br>
                Configurați schema bazei de date, apoi începem discutia</p>
            </div>
            """, unsafe_allow_html=True)
        else:
            for msg in st.session_state.messages:
                if msg["role"] == "user":
                    st.markdown(
                    """
                    <div class="msg-user">
                        <div>
                            <div class="bubble">{msg["content"]}</div>
                            <div class="timestamp">{msg.get("time", "")}</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    sql_html = f'<div class="sql-block">{msg["content"]}</div>'
                    st.markdown("""
                    <div class="msg-bot">
                        <div class="avatar">🗄️</div>
                        <div>
                            {sql_html}
                            <div class="timestamp">{msg.get("time", "")}</div>
                        </div>
                    </div>
                    """,
                     unsafe_allow_html=True
                    )

    st.markdown("---")

 
    with st.form("chat_form", clear_on_submit=True):
        question = st.text_input(
            "Your question",
            placeholder="e.g. Câți clienți sunt din București?",
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button("Genereaza SQL ↵", use_container_width=True)

    if submitted and question:
        now = datetime.now().strftime("%H:%M")

        st.session_state.messages.append({
            "role": "user",
            "content": question,
            "time": now,
        })

        if not model_loaded:
            sql = "⚠️ Modelul nu este încărcat — nu se poate genera SQL."
        else:
            with st.spinner("Se generează SQL..."):
                sql = generate_sql(
                    question=question,
                    model=model,
                    tokenizer=tokenizer,
                    schemas_raw=spider_schemas_raw,
                    db_id=st.session_state.active_db_id,
                    schema_text=st.session_state.active_schema,
                )

            save_to_history(
                question, st.session_state.active_schema, sql, st.session_state.session_id
            )

        st.session_state.messages.append({
            "role": "assistant",
            "content": sql,
            "time": now,
        })

        st.rerun()

  # Download current conversation
    if st.session_state.messages:
        conv_lines = []
        for msg in st.session_state.messages:
            role = "You" if msg["role"] == "user" else "SQL"
            conv_lines.append(f"[{msg.get('time', '')}] {role}: {msg['content']}")
        st.download_button(
            "⬇️ Descarca conversatia",
            data="\n\n".join(conv_lines),
            file_name="conversation.txt",
            mime="text/plain",
        )