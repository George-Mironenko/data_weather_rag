from app.api.models import HistoryResponse


def generate_retry_context(attempts: list[HistoryResponse]) -> str:
    if not attempts:
        return ""
    lines = ["Предыдущие попытки сгенерировать SQL были неудачными:"]
    for a in attempts:
        lines.append(
            f"\nПопытка {a.count_attempt}:\n"
            f"SQL: {a.sql}\n"
            f"Ошибка: {a.error}\n"
        )
    lines.append(
        "Проанализируй ошибки выше и сгенерируй НОВЫЙ корректный SQL. "
        "Выведи только SQL без пояснений."
    )
    return "\n".join(lines)