from typing import Dict, List

from db import get_connection


def load_schema_snapshot(settings) -> Dict[str, List[str]]:
    schema: Dict[str, List[str]] = {}

    try:
        with get_connection(settings) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT TABLE_NAME, COLUMN_NAME
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = %s
                    ORDER BY TABLE_NAME, ORDINAL_POSITION
                    """,
                    (settings.mysql_database,),
                )
                rows = cur.fetchall()

        for table_name, column_name in rows:
            schema.setdefault(table_name, []).append(column_name)

    except Exception as e:
        print(f"⚠️ Schema load error: {e}")
        return {}

    return schema


def schema_to_prompt_text(schema: Dict[str, List[str]]) -> str:
    if not schema:
        return "No tables found in the selected database."

    lines = []
    for table, cols in schema.items():
        lines.append(f"- {table}({', '.join(cols)})")

    return "\n".join(lines)