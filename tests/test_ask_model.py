import pytest
from app.services.sql_agent import run_sql_agent
from app.api.exceptions import SqlExecutionError, NetworkError
from app.api.models import ErrorResponse, SuccessResponse


def make_failing_generator(sql="SELEC 1"):
    calls = []
    async def fake_generate(prompt, question, ctx):
        calls.append(ctx)
        return sql
    return fake_generate, calls


def make_runner(fail_times: int, exc_factory=SqlExecutionError):
    calls = []
    def fake_run(sql):
        calls.append(sql)
        if len(calls) <= fail_times:
            if exc_factory is SqlExecutionError:
                raise SqlExecutionError("syntax error", original_sql=sql)
            raise exc_factory("network down")
        return [{"ok": True}]
    return fake_run, calls


@pytest.mark.asyncio
async def test_first_attempt_success_no_retry():
    gen_calls = []
    async def fake_generate(prompt, question, ctx):
        gen_calls.append(ctx)
        return "SELECT 1 AS id"

    run_calls = []
    def fake_run(sql):
        run_calls.append(sql)
        return [{"id": 1}]

    result = await run_sql_agent(
        "вопрос",
        max_retries=3,
        prompt="sys",
        generate_sql_fn=fake_generate,
        run_query_fn=fake_run,
    )

    assert isinstance(result, SuccessResponse)
    assert len(result.list_history) == 0
    assert len(gen_calls) == 1
    assert len(run_calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_times, expected_calls", [
    (0, 1),
    (1, 2),
    (2, 3),
])
async def test_success_after_n_failures(fail_times, expected_calls):
    fake_generate, gen_calls = make_failing_generator("SELECT broken")
    fake_run, run_calls = make_runner(fail_times=fail_times)

    result = await run_sql_agent(
        "вопрос",
        max_retries=3,
        prompt="sys",
        generate_sql_fn=fake_generate,
        run_query_fn=fake_run,
    )

    assert isinstance(result, SuccessResponse)
    assert len(gen_calls) == expected_calls, \
        f"expected {expected_calls} generation calls, got {len(gen_calls)}"
    assert len(run_calls) == expected_calls
    assert len(result.list_history) == fail_times


@pytest.mark.asyncio
async def test_zero_retries_no_attempts():
    fake_generate, gen_calls = make_failing_generator()
    fake_run, run_calls = make_runner(fail_times=999)

    result = await run_sql_agent(
        "вопрос",
        max_retries=0,
        prompt="sys",
        generate_sql_fn=fake_generate,
        run_query_fn=fake_run,
    )

    assert isinstance(result, ErrorResponse)
    assert len(gen_calls) == 0, "range(0) => ни одной итерации"
    assert len(run_calls) == 0
    assert len(result.list_history) == 0


@pytest.mark.asyncio
async def test_network_error_triggers_retries():
    fake_generate, gen_calls = make_failing_generator()
    fake_run, run_calls = make_runner(fail_times=999, exc_factory=NetworkError)

    result = await run_sql_agent(
        "вопрос",
        max_retries=3,
        prompt="sys",
        generate_sql_fn=fake_generate,
        run_query_fn=fake_run,
    )

    assert isinstance(result, ErrorResponse)
    assert len(gen_calls) == 3
    assert len(run_calls) == 3


@pytest.mark.asyncio
async def test_retry_context_contains_previous_error():
    seen_ctx = []

    async def fake_generate(prompt, question, ctx):
        seen_ctx.append(ctx)
        return "SELECT broken"

    def fake_run(sql):
        raise SqlExecutionError("syntax error near 'broken'", original_sql=sql)

    await run_sql_agent(
        "вопрос",
        max_retries=3,
        prompt="sys",
        generate_sql_fn=fake_generate,
        run_query_fn=fake_run,
    )

    assert len(seen_ctx) == 3
    assert not seen_ctx[0] or seen_ctx[0] == {}
    for ctx in seen_ctx[1:]:
        assert "syntax error" in str(ctx).lower(), \
            f"retry context должен содержать предыдущую ошибку, got: {ctx!r}"


@pytest.mark.asyncio
async def test_generator_receives_same_prompt_and_question_each_attempt():
    seen = []

    async def fake_generate(prompt, question, ctx):
        seen.append((prompt, question))
        return "SELECT broken"

    def fake_run(sql):
        raise SqlExecutionError("boom", original_sql=sql)

    await run_sql_agent(
        "вопрос-42",
        max_retries=3,
        prompt="SYS_PROMPT",
        generate_sql_fn=fake_generate,
        run_query_fn=fake_run,
    )

    assert len(seen) == 3
    for prompt, question in seen:
        assert prompt == "SYS_PROMPT"
        assert question == "вопрос-42"