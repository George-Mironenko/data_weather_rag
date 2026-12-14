import logging
import os
from typing import Any

import duckdb

from app.api.exceptions import SqlExecutionError, NetworkError

logger = logging.getLogger(__name__)


def _configure_s3(con: duckdb.DuckDBPyConnection) -> None:
    """Настраивает httpfs и S3-креды. Идемпотентно."""
    try:
        con.execute("INSTALL httpfs; LOAD httpfs;")
    except Exception as e:
        logger.warning("httpfs init failed: %s", e)
        raise NetworkError(f"Не удалось загрузить httpfs: {e}") from e

    key = os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("S3_ACCESS_KEY_ID")
    secret = os.getenv("AWS_SECRET_ACCESS_KEY") or os.getenv("S3_SECRET_ACCESS_KEY")
    region = os.getenv("AWS_DEFAULT_REGION") or os.getenv("S3_REGION")
    endpoint = os.getenv("S3_ENDPOINT") or os.getenv("AWS_ENDPOINT_URL")

    if key and secret:
        con.execute(f"SET s3_access_key_id='{key}';")
        con.execute(f"SET s3_secret_access_key='{secret}';")
    if region:
        con.execute(f"SET s3_region='{region}';")
    if endpoint:
        ep = endpoint.replace("http://", "").replace("https://", "").rstrip("/")
        con.execute(f"SET s3_endpoint='{ep}';")
        if endpoint.startswith("http://"):
            con.execute("SET s3_use_ssl=false;")
        else:
            con.execute("SET s3_use_ssl=true;")


def run_query(sql: str) -> list[dict[str, Any]]:
    """
    Выполняет SQL в DuckDB.
    Возвращает list[dict]. Пустой список — если данных нет.
    Бросает SqlExecutionError / NetworkError с осмысленным текстом.
    """
    con = None
    try:
        con = duckdb.connect()
        _configure_s3(con)

        cur = con.execute(sql)
        rows = cur.fetchall()
        columns = [d[0] for d in (cur.description or [])]
        data = [dict(zip(columns, row)) for row in rows]
        logger.info("DuckDB query OK: %d rows", len(data))
        return data

    except (SqlExecutionError, NetworkError):
        raise
    except duckdb.Error as e:
        msg = str(e)
        logger.error("DuckDB error: %s | sql=%s", msg, sql)
        # сетевые/доступные ошибки S3 отделяем от синтаксических
        if any(k in msg.lower() for k in ("s3", "http", "connection", "timeout", "network", "dns")):
            raise NetworkError(f"Ошибка доступа к S3: {msg}", original_sql=sql) from e
        raise SqlExecutionError(f"Ошибка выполнения SQL: {msg}", original_sql=sql) from e
    except Exception as e:
        logger.exception("Unknown DuckDB error")
        raise SqlExecutionError(f"Неизвестная ошибка DuckDB: {e}", original_sql=sql) from e
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass