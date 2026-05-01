import argparse
import sys
from typing import List, Sequence

from mysql.connector import Error as MySQLError
from tabulate import tabulate

# ✅ FIXED IMPORTS (removed src)
from config import Settings
from db import get_connection
from llm import generate_sql_from_text, repair_sql_from_error
from schema import load_schema_snapshot, schema_to_prompt_text
from sql_guard import is_safe_read_only_sql, missing_tables, normalize_sql


# ---------------- DB QUERY ---------------- #
def run_query(settings: Settings, sql: str) -> tuple[List[str], List[Sequence]]:
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchmany(settings.max_rows)
            columns = [desc[0] for desc in cur.description] if cur.description else []
    return columns, rows


# ---------------- ARG PARSER ---------------- #
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Text-to-SQL using Ollama + MySQL")
    parser.add_argument("question", type=str, help="Ask a question")
    parser.add_argument("--dry-run", action="store_true", help="Only generate SQL")
    return parser.parse_args()


# ---------------- MAIN ---------------- #
def main() -> None:
    args = parse_args()
    settings = Settings()

    if not settings.mysql_database:
        print("❌ MYSQL_DATABASE is not set in .env")
        sys.exit(1)

    schema = load_schema_snapshot(settings)
    schema_text = schema_to_prompt_text(schema)
    available_tables = list(schema.keys())

    result = generate_sql_from_text(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        question=args.question,
        schema_text=schema_text,
        max_rows=settings.max_rows,
    )

    # Handle LLM error
    if result.get("error"):
        print(f"\n❌ {result['error']}")
        sys.exit(1)

    sql = normalize_sql(result["sql"])
    explanation = result["explanation"]

    print("\n🧠 Generated SQL:\n")
    print(sql)

    if explanation:
        print("\n📘 Explanation:\n")
        print(explanation)

    # Safety check
    if not is_safe_read_only_sql(sql):
        print("\n❌ Blocked: Unsafe SQL")
        sys.exit(2)

    if args.dry_run:
        print("\n⚠️ Dry run: Query not executed")
        return

    retries = 2
    last_error = ""

    for attempt in range(retries + 1):
        absent = missing_tables(sql, available_tables)

        if absent:
            last_error = f"Missing tables: {', '.join(absent)}"
            if attempt == retries:
                print(f"\n❌ Failed: {last_error}")
                sys.exit(3)

            repair = repair_sql_from_error(
                base_url=settings.ollama_base_url,
                model=settings.ollama_model,
                broken_sql=sql,
                error_message=last_error,
                schema_text=schema_text,
                max_rows=settings.max_rows,
            )

            sql = normalize_sql(repair["sql"])
            print(f"\n🔁 Auto-corrected SQL (attempt {attempt + 2}):\n{sql}")
            continue

        try:
            columns, rows = run_query(settings, sql)
            break

        except MySQLError as exc:
            last_error = str(exc)

            if attempt == retries:
                print(f"\n❌ Execution failed: {last_error}")
                sys.exit(3)

            repair = repair_sql_from_error(
                base_url=settings.ollama_base_url,
                model=settings.ollama_model,
                broken_sql=sql,
                error_message=last_error,
                schema_text=schema_text,
                max_rows=settings.max_rows,
            )

            sql = normalize_sql(repair["sql"])
            print(f"\n🔁 Auto-corrected SQL (attempt {attempt + 2}):\n{sql}")

    print("\n📊 Query Output:\n")

    if not rows:
        print("No rows returned.")
        return

    print(tabulate(rows, headers=columns, tablefmt="github"))


if __name__ == "__main__":
    main()