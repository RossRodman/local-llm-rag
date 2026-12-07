"""The benchmark's results as Markdown: a summary table, then every answer."""

import re

from app.bench.runner import Bench, ModelRun
from app.bench.scoring import Result


def _seconds(ms: int | None) -> str:
    return f"{ms / 1000:.1f} s" if ms is not None else "-"


def _gb(n_bytes: int | None) -> str:
    return f"{n_bytes / 1e9:.1f} GB" if n_bytes else "-"


def _cell(text: str) -> str:
    return re.sub(r"\s+", " ", text).replace("|", "\\|").strip()


def memory(run: ModelRun) -> str:
    if not run.memory_bytes:
        return "-"
    where = (
        "GPU" if run.gpu_share == 1 else "CPU" if not run.gpu_share else f"{run.gpu_share:.0%} GPU"
    )
    return f"{_gb(run.memory_bytes)}, {where}"


def model_name(run: ModelRun) -> str:
    details = ", ".join(d for d in (run.parameter_size, run.quantization) if d)
    return f"`{run.model}` ({details})" if details else f"`{run.model}`"


def summary_table(bench: Bench) -> str:
    rows = [
        "| Model | Correct | Cites the page | Says when it can't answer | Invented citations "
        "| First answer | Then, first word | Speed | Memory |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for run in bench.runs:
        s = run.summary
        speed = f"{s.tokens_per_second:.0f} tokens/s" if s.tokens_per_second else "-"
        errors = f" ({s.errors} failed)" if s.errors else ""
        rows.append(
            f"| {model_name(run)} | {s.correct}/{s.answerable}{errors} "
            f"| {s.cites_source}/{s.answerable} | {s.said_not_found}/{s.unanswerable} "
            f"| {s.invalid_citations} | {_seconds(run.cold_first_token_ms)} "
            f"| {_seconds(s.first_token_ms)} | {speed} | {memory(run)} |"
        )
    return "\n".join(rows)


def search_line(bench: Bench) -> str:
    """How well the search did: the same for every chat model, so from the first run."""
    if not bench.runs:
        return ""
    answerable = [r for r in bench.runs[0].results if not r.not_found_expected and not r.error]
    found = [r for r in answerable if r.found_at is not None]
    first = [r for r in found if r.found_at == 1]
    return (
        f"Search: the passage with the answer was among the {bench.answer_passages} the model "
        f"reads for {len(found)} of {len(answerable)} questions, and first for {len(first)}."
    )


def _answer_row(result: Result) -> str:
    mark = "✓" if result.correct else "✗"
    if result.error:
        answer = f"**Error:** {result.error}"
    else:
        answer = result.answer
        if result.invalid_citations:
            answer += f" *(invented citations: {result.invalid_citations})*"
    found = "-" if result.not_found_expected else (str(result.found_at or "not found"))
    cites = "-" if result.not_found_expected else ("yes" if result.cites_source else "no")
    return (
        f"| {mark} | {_cell(result.question)} | {_cell(answer)} | {found} | {cites} "
        f"| {_seconds(result.total_ms)} |"
    )


def markdown(bench: Bench, *, questions_file: str) -> str:
    count = len(bench.runs[0].results) if bench.runs else 0
    parts = [
        f"# Benchmark: {bench.machine}",
        "",
        f"{bench.ollama}, {bench.date}. {count} questions about the sample PDFs "
        f"(`{questions_file}`). Each model reads {bench.answer_passages} passages in a "
        f"{bench.chat_context:,}-token context; embeddings by `{bench.embed_model}`.",
        "",
        summary_table(bench),
        "",
        search_line(bench),
        "",
        "- **Correct**: the answer has the expected facts, of the questions the documents answer.",
        "- **Cites the page**: the answer cites the passage with the answer.",
        "- **Says when it can't answer**: replies \"I couldn't find this in the documents.\" "
        "to the questions they don't answer, instead of guessing.",
        "- **Invented citations**: citation numbers that match none of the passages it read.",
        "- **First answer**: from the question to the first word, loading the model included. "
        "**Then, first word** and **Speed**: medians over the other answers.",
        "- **Memory**: the loaded model with its context window, and where it runs.",
    ]
    for run in bench.runs:
        parts += [
            "",
            f"## {run.model}",
            "",
            "| | Question | Answer | Passage with the answer ranked | Cited | Time |",
            "|---|---|---|---|---|---|",
            *(_answer_row(result) for result in run.results),
        ]
    return "\n".join(parts) + "\n"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")
