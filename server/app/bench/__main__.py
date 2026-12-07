"""Benchmark the chat models on this machine: how right, how fast, how much memory.

Asks the questions in samples/questions.toml with each downloaded chat model,
through the running server, scores the answers and writes the results to
benchmarks/ as Markdown (a summary table, then every answer) and JSON.

    cp samples/*.pdf documents/       # once, then wait for them to be indexed
    cd server
    uv run python -m app.bench                                  # every chat model
    uv run python -m app.bench --models llama3.2:3b,qwen2.5:3b

Run it on the machine itself (not in a container), so it can tell the hardware.
"""

import argparse
import asyncio
import sys
from pathlib import Path

import httpx

from app.bench import machine, report
from app.bench.runner import Bench, BenchError, Runner
from app.bench.scoring import Result, load_questions
from app.config import get_settings


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.bench", description="Benchmark the chat models on this machine."
    )
    parser.add_argument(
        "--api", default="http://localhost:8000", help="The API server (default: %(default)s)"
    )
    parser.add_argument(
        "--ollama",
        default=None,
        help="The Ollama the server uses, to measure memory (default: OLLAMA_URL)",
    )
    parser.add_argument(
        "--models", default="", help="Comma-separated chat models (default: every downloaded one)"
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path("../samples/questions.toml"),
        help="The questions (default: %(default)s)",
    )
    parser.add_argument(
        "--machine", default=None, help='Names the hardware, e.g. "Desktop, RTX 4070 12 GB"'
    )
    parser.add_argument(
        "--out", type=Path, default=Path("../benchmarks"), help="Where to write the results"
    )
    return parser.parse_args()


def _progress(model: str, index: int, total: int, result: Result) -> None:
    if index == 0:
        print(f"\n{model}", file=sys.stderr)
    mark = "\033[32m✓\033[0m" if result.correct else "\033[31m✗\033[0m"
    seconds = f"{result.total_ms / 1000:5.1f} s" if result.total_ms is not None else "    - "
    detail = f"  {result.error}" if result.error else ""
    print(f"  {mark} {seconds}  {result.question}{detail}", file=sys.stderr)


async def main() -> int:
    args = _arguments()
    questions = load_questions(args.questions)
    ollama_url = args.ollama or get_settings().ollama_url
    hardware = args.machine or machine.describe()
    models = [m.strip() for m in args.models.split(",") if m.strip()]

    async with (
        httpx.AsyncClient(base_url=args.api, timeout=30) as api,
        httpx.AsyncClient(base_url=ollama_url, timeout=30) as ollama,
    ):
        print(f"{hardware}: {len(questions)} questions", file=sys.stderr)
        try:
            bench = await Runner(api, ollama).run(
                questions, machine=hardware, models=models, progress=_progress
            )
        except BenchError as error:
            print(f"Can't run the benchmark: {error}", file=sys.stderr)
            return 1

    _write(bench, args.out, args.questions)
    return 0


def _write(bench: Bench, out: Path, questions: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    name = f"{bench.date}-{report.slug(bench.machine)}"
    markdown = out / f"{name}.md"
    markdown.write_text(report.markdown(bench, questions_file=f"samples/{questions.name}"))
    (out / f"{name}.json").write_text(bench.model_dump_json(indent=2) + "\n")
    print(f"\n{report.summary_table(bench)}\n\n{report.search_line(bench)}\n")
    print(f"Every answer: {markdown}")


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
