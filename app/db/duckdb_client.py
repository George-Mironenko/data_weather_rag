from os import getenv
import json

import duckdb

from app.api.exceptions import SqlExecutionError


S3_KEY = getenv("S3_KEY")
S3_SECRET = getenv("S3_SECRET")

if not S3_KEY or not S3_SECRET:
    raise RuntimeError("S3_KEY и S3_SECRET обязательны")

con = duckdb.connect(":memory:")

con.execute(f"""
    CREATE OR REPLACE SECRET selectel (
        TYPE S3,
        KEY_ID '{S3_KEY}',
        SECRET '{S3_SECRET}',
        REGION 'ru-1',
        ENDPOINT 's3.storage.selcloud.ru',
        URL_STYLE 'path',
        USE_SSL true
    );
""")

LIMIT_ROWS = 10_000

def run_query(sql: str) -> list[dict] | None:
    safe_sql = f"SELECT * FROM ({sql}) AS _sub LIMIT {LIMIT_ROWS}"
    cur = con.cursor()
    try:
        df = cur.execute(safe_sql).fetchdf()
        return json.loads(df.to_json(orient="records", date_format="iso"))

    except (duckdb.ParserException, duckdb.BinderException, duckdb.CatalogException) as e:
        raise SqlExecutionError(
            message=f"Ошибка в структуре или синтаксисе SQL: {e}",
            original_sql=sql
        ) from e
    except (duckdb.ConversionException, duckdb.OutOfRangeException, duckdb.InvalidInputException) as e:
        raise SqlExecutionError(
            message=f"Ошибка в данных при выполнении SQL: {e}",
            original_sql=sql,
        ) from e
    # TODO: Сделать и внедрить ошибку при сети
    except duckdb.HTTPException as e:
        raise Exception(f"Сетевая ошибка HTTP/S3 или загрузки расширения: {e}") from e
    except (duckdb.IOException, duckdb.ConnectionException) as e:
        raise Exception(f"Ошибка соединения или ввода-вывода: {e}") from e
    except duckdb.Error as e:
        raise Exception(f"Любая другая ошибка DuckDB: {e}") from e
    except Exception as e:
        raise Exception("Любая ошибка") from e

    finally:
        cur.close()