"""Sequential runner for the opt-in live PostgreSQL + Ollama end-to-end suite.

Usage (inside ai-dev against an isolated local *_live or *_test database):
    RUN_LIVE_POSTGRES_TESTS=1 \
    DATABASE_URL=postgresql+asyncpg://ai_test:ai_test_local@ai-postgres-test:5432/ai_learning_live \
    JWT_SECRET=<at-least-32-char-secret> \
    LLM_PROVIDER=ollama \
    OLLAMA_HOST=http://ai-ollama:11434 \
    CHAT_MODEL=gemma3:4b \
    JUDGE_MODEL=gemma3:4b \
    EMBEDDING_MODEL=qwen3-embedding:4b \
    OLLAMA_EMBEDDING_DIMENSIONS=1536 \
    python -m tests.ai.integration.run_live_postgres_suite

Optional:
    --steps ingestion quiz attempt assignment tutor evaluation
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from tests.ai.integration.live_postgres_common import (
    require_jwt_secret,
    require_live_postgres_opt_in,
    validate_isolated_database_url,
)

STEPS: list[tuple[str, str]] = [
    ("ingestion", "tests.ai.integration.live_postgres_ingestion"),
    ("quiz", "tests.ai.integration.live_postgres_quiz"),
    ("attempt", "tests.ai.integration.live_postgres_attempt"),
    ("assignment", "tests.ai.integration.live_postgres_assignment"),
    ("tutor", "tests.ai.integration.live_postgres_tutor"),
    ("evaluation", "tests.ai.integration.live_postgres_evaluation"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run live PostgreSQL workflow scripts in order.")
    parser.add_argument(
        "--steps",
        nargs="+",
        choices=[name for name, _ in STEPS],
        default=[name for name, _ in STEPS],
        help="Subset of workflow steps to run (in canonical order).",
    )
    args = parser.parse_args()

    require_live_postgres_opt_in()
    require_jwt_secret()
    validate_isolated_database_url(os.environ.get("DATABASE_URL", ""))

    selected = set(args.steps)
    ordered = [(name, module) for name, module in STEPS if name in selected]

    with tempfile.TemporaryDirectory(prefix="live_pg_suite_") as tmpdir:
        state_file = str(Path(tmpdir) / "state.json")
        env = os.environ.copy()
        env["LIVE_PG_STATE_FILE"] = state_file

        for name, module in ordered:
            print(f"\n=== Running live PostgreSQL step: {name} ({module}) ===", flush=True)
            proc = subprocess.run([sys.executable, "-m", module], env=env, check=False)
            if proc.returncode != 0:
                print(f"\nFAILED at step {name!r} (exit code {proc.returncode}).", file=sys.stderr)
                return proc.returncode

    print("\nALL selected live PostgreSQL workflow steps succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
