import json
from typing import Any, Dict

import requests


def _build_prompt(question: str, schema_text: str, max_rows: int) -> str:
    return f"""
You are a MySQL SQL generation assistant.
Generate one safe SQL query for the user question.

Rules:
1) Return only JSON with keys: sql, explanation
2) SQL must be read-only (SELECT/CTE only)
3) Use only tables and columns from this schema:
{schema_text}
4) Prefer explicit column names (avoid SELECT *)
5) Add LIMIT {max_rows} if needed
6) If ambiguous, assume reasonably and explain

User question:
{question}
""".strip()


# ---------------- GENERATE SQL ---------------- #
def generate_sql_from_text(
    *,
    base_url: str,
    model: str,
    question: str,
    schema_text: str,
    max_rows: int,
) -> Dict[str, Any]:
    prompt = _build_prompt(question, schema_text, max_rows)

    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/api/generate",
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1},
            },
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json()

        raw_text = payload.get("response", "").strip()

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            parsed = {
                "sql": raw_text,
                "explanation": "⚠️ Model returned non-JSON output",
            }

        return {
            "sql": str(parsed.get("sql", "")).strip(),
            "explanation": str(parsed.get("explanation", "")).strip(),
            "raw": payload,
        }

    except Exception as e:
        return {
            "sql": "",
            "explanation": "",
            "error": f"LLM Error: {str(e)}",
        }


# ---------------- REPAIR SQL ---------------- #
def repair_sql_from_error(
    *,
    base_url: str,
    model: str,
    broken_sql: str,
    error_message: str,
    schema_text: str,
    max_rows: int,
) -> Dict[str, Any]:
    prompt = f"""
You are a MySQL SQL repair assistant.
Fix the SQL query so it runs on the provided schema.

Rules:
1) Return only JSON with keys: sql, explanation
2) Keep it read-only (SELECT/CTE only)
3) Use only tables and columns from schema
4) Do not invent columns
5) Add LIMIT {max_rows} if needed

Schema:
{schema_text}

Broken SQL:
{broken_sql}

MySQL error:
{error_message}
""".strip()

    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/api/generate",
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1},
            },
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json()

        raw_text = payload.get("response", "").strip()

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            parsed = {
                "sql": broken_sql,
                "explanation": "⚠️ Failed to parse repair response",
            }

        return {
            "sql": str(parsed.get("sql", "")).strip(),
            "explanation": str(parsed.get("explanation", "")).strip(),
            "raw": payload,
        }

    except Exception as e:
        return {
            "sql": broken_sql,
            "explanation": f"⚠️ Repair failed: {str(e)}",
        }