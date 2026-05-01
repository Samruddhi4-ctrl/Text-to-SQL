from typing import List, Sequence, Tuple
import time

import pandas as pd
import streamlit as st
from mysql.connector import Error as MySQLError

# ✅ FIXED IMPORTS (no src)
from config import Settings
from db import get_connection
from llm import generate_sql_from_text, repair_sql_from_error
from schema import load_schema_snapshot, schema_to_prompt_text
from sql_guard import is_safe_read_only_sql, missing_tables, normalize_sql


# ---------------- DB QUERY ---------------- #
def run_query(settings: Settings, sql: str) -> Tuple[List[str], List[Sequence]]:
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchmany(settings.max_rows)
            columns = [desc[0] for desc in cur.description] if cur.description else []
    return columns, rows


# ---------------- MAIN LOGIC ---------------- #
def generate_and_execute(settings: Settings, question: str):
    schema = load_schema_snapshot(settings)
    schema_text = schema_to_prompt_text(schema)
    available_tables = list(schema.keys())

    result = generate_sql_from_text(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        question=question,
        schema_text=schema_text,
        max_rows=settings.max_rows,
    )

    sql = normalize_sql(result["sql"])
    explanation = result["explanation"]

    # Safety check
    if not is_safe_read_only_sql(sql):
        return {"ok": False, "error": "Blocked: Unsafe SQL.", "sql": sql, "explanation": explanation}

    retries = 2
    last_error = ""

    for attempt in range(retries + 1):
        absent = missing_tables(sql, available_tables)

        # Missing table fix
        if absent:
            last_error = f"Missing tables: {', '.join(absent)}"
            if attempt == retries:
                return {"ok": False, "error": last_error, "sql": sql, "explanation": explanation}

            repair = repair_sql_from_error(
                base_url=settings.ollama_base_url,
                model=settings.ollama_model,
                broken_sql=sql,
                error_message=last_error,
                schema_text=schema_text,
                max_rows=settings.max_rows,
            )
            sql = normalize_sql(repair["sql"])
            continue

        # Execute query
        try:
            columns, rows = run_query(settings, sql)
            return {
                "ok": True,
                "sql": sql,
                "explanation": explanation,
                "columns": columns,
                "rows": rows,
            }

        except MySQLError as exc:
            last_error = str(exc)
            if attempt == retries:
                return {"ok": False, "error": last_error, "sql": sql, "explanation": explanation}

            repair = repair_sql_from_error(
                base_url=settings.ollama_base_url,
                model=settings.ollama_model,
                broken_sql=sql,
                error_message=last_error,
                schema_text=schema_text,
                max_rows=settings.max_rows,
            )
            sql = normalize_sql(repair["sql"])

    return {"ok": False, "error": "Unknown error", "sql": sql, "explanation": explanation}


# ---------------- STREAMLIT UI ---------------- #
def main():
    st.set_page_config(page_title="AI Text-to-SQL", page_icon="🤖")

    st.title("🤖 AI Text-to-SQL App")
    st.caption("Ollama (llama3.2:1b) + MySQL | Safe Read-Only Queries")

    settings = Settings()

    if not settings.mysql_database:
        st.error("❌ MYSQL_DATABASE is not set in .env")
        return

    # Query history
    if "history" not in st.session_state:
        st.session_state.history = []

    question = st.text_area(
        "💬 Enter your question",
        placeholder="e.g. show top 5 products by rating",
        height=120,
    )

    st.markdown("### 💡 Example Queries")
    st.markdown("""
    - show top 5 products by rating  
    - products with stock less than 20  
    - average price by category_id  
    """)

    if st.button("🚀 Generate & Run"):
        if not question.strip():
            st.warning("Please enter a question")
            return

        start_time = time.time()

        with st.spinner("Generating SQL and fetching results..."):
            result = generate_and_execute(settings, question.strip())

        end_time = time.time()

        # Save history
        st.session_state.history.append(question)

        st.subheader("🧠 Generated SQL")
        st.code(result.get("sql", ""), language="sql")

        if result.get("explanation"):
            st.subheader("📘 Explanation")
            st.write(result["explanation"])

        if not result.get("ok"):
            st.error(result.get("error", "Query failed"))
            return

        rows = result.get("rows", [])
        columns = result.get("columns", [])

        st.subheader("📊 Results")

        if not rows:
            st.info("No results found")
            return

        df = pd.DataFrame(rows, columns=columns)
        st.dataframe(df, use_container_width=True)

        # Download CSV
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download CSV",
            csv,
            "results.csv",
            "text/csv",
        )

        # Execution time
        st.caption(f"⏱ Executed in {round(end_time - start_time, 2)} seconds")

    # Sidebar history
    st.sidebar.title("🕘 Recent Queries")
    for q in st.session_state.history[-5:][::-1]:
        st.sidebar.write(q)


if __name__ == "__main__":
    main()