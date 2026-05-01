from contextlib import contextmanager
from typing import Generator

import mysql.connector
from mysql.connector.connection import MySQLConnection

# ✅ FIXED IMPORT (removed src)
from config import Settings


def create_connection(settings: Settings) -> MySQLConnection:
    return mysql.connector.connect(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=settings.mysql_database,
    )


@contextmanager
def get_connection(settings: Settings) -> Generator[MySQLConnection, None, None]:
    conn = create_connection(settings)
    try:
        yield conn
    finally:
        if conn.is_connected():
            conn.close()