import pytest

from app.db.duckdb_client import run_query
from app.api.exceptions import SqlExecutionError


# test_<что_тестируем>_<условие>_<ожидаемый_результат>
@pytest.mark.parametrize(
    ("query", "expected_result"),
    [
        ("SELECT 1 AS id, 'alice' AS name", [{"id": 1, "name": "alice"}]),
        ("SELECT 2 + 2 AS sum_val", [{"sum_val": 4}]),
        ("SELECT 1 WHERE 1 = 0", []),
        ("SELECT NULL", [{'NULL':None}]),
    ]
)
def test_run_query_valid_queries(query: str, expected_result: list):
    result = run_query(query)
    assert result == expected_result

@pytest.mark.parametrize(
    ("query", "exception_text"),
    [
        ("SELEC 1 AS num;",  "ошибка в структуре или синтаксисе sql"),
        ("SELECT * FROM invalid_table", "ошибка в структуре или синтаксисе sql")
    ]

)
def test_run_query_invalid_syntax_raises_sql_execution_error(
        query: str,
        exception_text: str,
):
    with pytest.raises(SqlExecutionError) as exc_info:
        run_query(query)

    assert exception_text.lower() in str(exc_info.value).lower()

