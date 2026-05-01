import re
from typing import Iterable, List, Set


FORBIDDEN_PATTERNS = [
    r"\bINSERT\b",
    r"\bUPDATE\b",
    r"\bDELETE\b",
    r"\bDROP\b",
    r"\bALTER\b",
    r"\bTRUNCATE\b",
    r"\bCREATE\b",
    r"\bREPLACE\b",
    r"\bGRANT\b",
    r"\bREVOKE\b",
]


def normalize_sql(sql: str) -> str:
    return sql.strip().rstrip(";").strip()


def is_safe_read_only_sql(sql: str) -> bool:
    clean_sql = normalize_sql(sql)
    if not clean_sql:
        return False

    upper_sql = clean_sql.upper()

    # ✅ Must start with SELECT or WITH
    if not (upper_sql.startswith("SELECT") or upper_sql.startswith("WITH")):
        return False

    # ✅ Block multiple statements (basic injection prevention)
    if ";" in clean_sql:
        return False

    # ✅ Block forbidden keywords
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, clean_sql, flags=re.IGNORECASE):
            return False

    return True


def extract_table_references(sql: str) -> List[str]:
    clean_sql = normalize_sql(sql)

    # Handles FROM, JOIN, subqueries better
    pattern = r"\b(?:FROM|JOIN)\s+([`A-Za-z0-9_.]+)"
    matches = re.findall(pattern, clean_sql, flags=re.IGNORECASE)

    tables: List[str] = []
    for match in matches:
        token = match.strip("`")

        # Remove database prefix if exists (db.table)
        if "." in token:
            token = token.split(".")[-1]

        token = token.strip("`")
        if token:
            tables.append(token)

    return tables


def missing_tables(sql: str, available_tables: Iterable[str]) -> Set[str]:
    available = {t.lower() for t in available_tables}
    missing: Set[str] = set()

    for table in extract_table_references(sql):
        if table.lower() not in available:
            missing.add(table)

    return missing