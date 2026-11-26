"""知屿命令行入口，作者与维护者：敖广川。"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path

from .evaluation import EvaluationService, load_cases
from .service import Workbench


def _print(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aogc-hub", description="敖广川的个人知识工作台")
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve = subparsers.add_parser("serve", help="启动本地工作台")
    serve.add_argument("--host", default=os.getenv("AOGC_HOST", "127.0.0.1"))
    serve.add_argument("--port", type=int, default=int(os.getenv("AOGC_PORT", "8000")))

    ingest = subparsers.add_parser("ingest", help="导入 UTF-8 文本或 Markdown")
    ingest.add_argument("path", type=Path)
    ingest.add_argument("--title")

    ask = subparsers.add_parser("ask", help="基于知识库回答")
    ask.add_argument("question")
    ask.add_argument("--session")

    evaluate = subparsers.add_parser("evaluate", help="运行 JSON 或 JSONL 评测")
    evaluate.add_argument("path", type=Path)

    subparsers.add_parser("stats", help="查看工作台统计")
    subparsers.add_parser("demo", help="导入内置示例资料")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    workbench = Workbench()
    if args.command == "serve":
        import uvicorn

        uvicorn.run("aogc_hub.api:app", host=args.host, port=args.port, reload=False)
        return
    if args.command == "ingest":
        _print(workbench.ingest_file(args.path, args.title))
        return
    if args.command == "ask":
        _print(asdict(workbench.ask(args.question, args.session)))
        return
    if args.command == "evaluate":
        _print(EvaluationService(workbench).run(load_cases(args.path)))
        return
    if args.command == "stats":
        _print(workbench.store.stats())
        return
    if args.command == "demo":
        sample = Path(__file__).resolve().parents[2] / "examples" / "demo_notes.md"
        if not sample.exists():
            sample = Path.cwd() / "examples" / "demo_notes.md"
        _print(workbench.ingest_file(sample, "知屿使用手册"))


if __name__ == "__main__":
    main()
