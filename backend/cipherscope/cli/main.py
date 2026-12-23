"""Command-line interface for CipherScope with Rich output, interactive TUI, and Desktop launcher."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from cipherscope import __version__
from cipherscope.analysis.detector import detect_input
from cipherscope.analysis.magic import run_magic
from cipherscope.analysis.stats import analyze_text
from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload
from cipherscope.files.inspector import inspect_file
from cipherscope.files.stego import analyze_stego
from cipherscope.pipeline.engine import import_recipe, run_pipeline


def _read_input_payload(text: str | None, file_path: str | None) -> DataPayload:
    if text is not None:
        return DataPayload.from_text(text)
    if file_path:
        return DataPayload.from_bytes(Path(file_path).read_bytes())
    if not sys.stdin.isatty():
        return DataPayload.from_bytes(sys.stdin.buffer.read())
    return DataPayload.from_text("")


def _parse_kv_params(items: list[str] | None) -> dict[str, Any]:
    params: dict[str, Any] = {}
    for item in items or []:
        if "=" not in item:
            raise SystemExit(f"Invalid --param '{item}'. Expected key=value.")
        k, v = item.split("=", 1)
        if v.lower() in ("true", "false"):
            params[k] = v.lower() == "true"
        else:
            params[k] = v
    return params


def _print_banner(console: Console, ops_count: int) -> None:
    grid = Table.grid(expand=True, padding=(0, 2))
    grid.add_column()
    grid.add_row("[bold deep_sky_blue1]◈ CipherScope[/] [dim]v" + __version__ + "[/] — Cryptanalysis Framework & Workbench")
    grid.add_row(f"[slate_blue1]{ops_count} operations loaded[/] · Desktop GUI · Terminal TUI · Web Workbench · Headless CLI")
    grid.add_row("")
    grid.add_row("  [bold cyan]cipherscope desktop[/]              Launch native desktop application window")
    grid.add_row("  [bold gold1]cipherscope tui[/]                  Launch interactive full-screen Terminal UI")
    grid.add_row("  [bold spring_green2]cipherscope serve[/]                Start web workbench at http://127.0.0.1:8000")
    grid.add_row("  [bold white]cipherscope magic -t \"...\"[/]       Automated multi-layer cipher & encoding cracker")
    grid.add_row("  [bold white]cipherscope analyze -t \"...\"[/]     Entropy, IC, Chi², frequency chart & Kasiski")
    grid.add_row("  [bold white]cipherscope inspect <file>[/]       Binary signatures, hashes, entropy & embedded scan")
    grid.add_row("  [bold white]cipherscope stego <file>[/]         Image & WAV PCM LSB steganography extractor")
    console.print(Panel(grid, border_style="#233044", padding=(1, 2)))


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    console = Console()
    parser = argparse.ArgumentParser(prog="cipherscope", description="CipherScope cryptanalysis framework")
    sub = parser.add_subparsers(dest="command", required=False)

    p_list = sub.add_parser("list", help="List all registered operations and plugins")
    p_list.add_argument("--json", action="store_true")

    p_run = sub.add_parser("run", help="Run a single operation")
    p_run.add_argument("op_id", help="Operation ID")
    p_run.add_argument("--text", "-t", default=None)
    p_run.add_argument("--file", "-f", default=None)
    p_run.add_argument("--param", "-p", action="append", default=[])
    p_run.add_argument("--json", action="store_true")

    p_pipe = sub.add_parser("pipeline", help="Run a saved JSON recipe")
    p_pipe.add_argument("recipe_file", help="Path to recipe JSON")
    p_pipe.add_argument("--text", "-t", default=None)
    p_pipe.add_argument("--file", "-f", default=None)
    p_pipe.add_argument("--json", action="store_true")

    p_analyze = sub.add_parser("analyze", help="Analyze text statistics and auto-detect format")
    p_analyze.add_argument("--text", "-t", default=None)
    p_analyze.add_argument("--file", "-f", default=None)
    p_analyze.add_argument("--lang", default="auto", choices=["auto", "EN", "RU"])
    p_analyze.add_argument("--json", action="store_true")

    p_magic = sub.add_parser("magic", help="Automatically search for encodings/ciphers")
    p_magic.add_argument("--text", "-t", default=None)
    p_magic.add_argument("--file", "-f", default=None)
    p_magic.add_argument("--lang", default="auto", choices=["auto", "EN", "RU"])
    p_magic.add_argument("--timeout", type=int, default=3500)
    p_magic.add_argument("--max-results", type=int, default=8)
    p_magic.add_argument("--json", action="store_true")

    p_inspect = sub.add_parser("inspect", help="Inspect file signatures, hashes, entropy, metadata, strings")
    p_inspect.add_argument("file_path")
    p_inspect.add_argument("--json", action="store_true")

    p_stego = sub.add_parser("stego", help="Extract LSB steganography data from image or WAV")
    p_stego.add_argument("file_path")
    p_stego.add_argument("--channels", default="RGB")
    p_stego.add_argument("--bit-plane", type=int, default=0)
    p_stego.add_argument("--max-bytes", type=int, default=512)
    p_stego.add_argument("--json", action="store_true")

    p_tui = sub.add_parser("tui", help="Launch the interactive full-screen Terminal UI (Textual)")
    p_tui.add_argument("--text", "-t", default=None)
    p_tui.add_argument("--file", "-f", default=None)

    p_desk = sub.add_parser("desktop", help="Launch native Desktop application window")
    p_desk.add_argument("--host", default="127.0.0.1")
    p_desk.add_argument("--port", type=int, default=0)
    p_desk.add_argument("--width", type=int, default=1440)
    p_desk.add_argument("--height", type=int, default=900)

    p_serve = sub.add_parser("serve", help="Start the CipherScope web workbench server")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)
    reg = initialize_registry()

    if not args.command:
        _print_banner(console, len(reg.list_all()))
        return 0

    if args.command == "list":
        if args.json:
            print(json.dumps(reg.to_metadata_list(), ensure_ascii=False, indent=2))
            return 0
        tbl = Table(title=f"CipherScope Operations ({len(reg.list_all())})", border_style="#233044")
        tbl.add_column("Category", style="cyan", no_wrap=True)
        tbl.add_column("ID", style="bold #7dd3fc", no_wrap=True)
        tbl.add_column("Name (EN / RU)", style="white")
        tbl.add_column("Source", style="dim")
        for op in reg.list_all():
            tbl.add_row(op.category.value, op.id, f"{op.name} / {op.name_ru}", op.source)
        console.print(tbl)
        return 0

    if args.command == "run":
        payload = _read_input_payload(args.text, args.file)
        res = run_pipeline(payload, [{"op_id": args.op_id, "params": _parse_kv_params(args.param)}])
        if res["errors"]:
            print(f"ERROR: {res['errors'][0]['message']}", file=sys.stderr)
            return 1
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else res["output"]["text"])
        return 0

    if args.command == "pipeline":
        raw_recipe = Path(args.recipe_file).read_text(encoding="utf-8")
        _, steps = import_recipe(raw_recipe)
        payload = _read_input_payload(args.text, args.file)
        res = run_pipeline(payload, steps)
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else res["output"]["text"])
        return 0 if not res["errors"] else 1

    if args.command == "analyze":
        payload = _read_input_payload(args.text, args.file)
        detections = detect_input(payload)
        stats = analyze_text(payload, language=args.lang)
        if args.json:
            print(json.dumps({"detections": detections, "stats": stats}, ensure_ascii=False, indent=2))
            return 0
        tbl = Table(title="Signal Telemetry", border_style="#233044")
        tbl.add_column("Metric", style="cyan")
        tbl.add_column("Value", justify="right", style="bold white")
        tbl.add_row("Bytes / Chars", f"{stats['byte_length']} B / {stats['char_length']} chars")
        tbl.add_row("Shannon Entropy", f"{stats['entropy_bytes']:.4f} bits/byte")
        tbl.add_row("IC (EN / RU)", f"{stats['ic_en']:.4f} / {stats['ic_ru']:.4f}")
        tbl.add_row("Chi-Squared (EN / RU)", f"{stats['chi_sq_en']} / {stats['chi_sq_ru']}")
        console.print(tbl)
        if detections:
            dt = Table(title="Heuristic Auto-Detection", border_style="#233044")
            dt.add_column("Format / Cipher", style="bold white")
            dt.add_column("Confidence", justify="right", style="gold1")
            dt.add_column("Reason", style="grey70")
            for d in detections:
                dt.add_row(d["label"], f"{d['confidence']:.0%}", d["reason"])
            console.print(dt)
        return 0

    if args.command == "magic":
        payload = _read_input_payload(args.text, args.file)
        res = run_magic(payload, max_results=args.max_results, timeout_ms=args.timeout, language=args.lang)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        tbl = Table(
            title=f"Magic Hypotheses ({res['total_candidates']} tested in {res['elapsed_ms']} ms)",
            border_style="#233044",
        )
        tbl.add_column("#", justify="right", style="dim", width=3)
        tbl.add_column("Conf", justify="right", style="bold gold1", width=6)
        tbl.add_column("Lang", width=4, style="cyan")
        tbl.add_column("Recipe / Hypothesis", style="bold #7dd3fc")
        tbl.add_column("Decrypted Preview", style="spring_green2")
        for i, item in enumerate(res["results"], 1):
            tbl.add_row(
                str(i),
                f"{item['confidence']:.0%}",
                item["language"],
                item["description"],
                item["output_preview"].replace("\n", " ")[:90],
            )
        console.print(tbl)
        return 0

    if args.command == "inspect":
        data = Path(args.file_path).read_bytes()
        info = inspect_file(data, filename=Path(args.file_path).name)
        if args.json:
            print(json.dumps(info, ensure_ascii=False, indent=2))
            return 0
        tbl = Table(title=f"File Inspector: {info['filename']}", border_style="#233044")
        tbl.add_column("Field", style="cyan")
        tbl.add_column("Value", style="white")
        tbl.add_row("Detected Type", f"{info['file_type']} ({info['mime_type']})")
        tbl.add_row("Size", f"{info['size_bytes']:,} bytes")
        tbl.add_row("Shannon Entropy", f"{info['entropy']:.4f} / 8.0000")
        tbl.add_row("SHA-256", info["hashes"]["sha256"])
        tbl.add_row("Embedded Signatures", str(len(info["embedded_signatures"])))
        console.print(tbl)
        return 0

    if args.command == "stego":
        data = Path(args.file_path).read_bytes()
        res = analyze_stego(
            data,
            filename=Path(args.file_path).name,
            channels=args.channels,
            bit_plane=args.bit_plane,
            max_bytes=args.max_bytes,
            include_planes=False,
        )
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        console.print(
            Panel(
                res["lsb"]["ascii_head"] or res["lsb"]["text_preview"][:400],
                title=f"LSB Stego ({res['filename']} · {args.channels} bit {args.bit_plane})",
                border_style="#233044",
            )
        )
        return 0

    if args.command == "tui":
        from cipherscope.tui.app import run_tui

        init_text = None
        if args.text is not None:
            init_text = args.text
        elif args.file:
            init_text = Path(args.file).read_text(encoding="utf-8", errors="replace")
        return run_tui(initial_text=init_text)

    if args.command == "desktop":
        from cipherscope.desktop.app import launch_desktop

        return launch_desktop(host=args.host, port=args.port, width=args.width, height=args.height)

    if args.command == "serve":
        import uvicorn

        console.print(f"[bold spring_green2]◈ CipherScope Web Workbench[/] → [underline]http://{args.host}:{args.port}[/]")
        uvicorn.run("cipherscope.api.app:app", host=args.host, port=args.port, reload=False)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
