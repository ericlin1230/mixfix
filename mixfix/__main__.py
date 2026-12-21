"""CLI entry point for MixFix (local studio server OR batch CLI processor)."""

from __future__ import annotations

import argparse
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from .models import PRESETS, MixConfig
from .pipeline import process_audio_file
from .separator import detect_hardware, has_audio_separator


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="mixfix",
        description="MixFix — Local AI Stem-Based Auto-Mix & Audio Restorer",
    )
    sub = parser.add_subparsers(dest="command")

    # `mixfix serve` (default)
    serve_p = sub.add_parser("serve", help="Launch local Web UI studio")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8765)
    serve_p.add_argument("--no-browser", action="store_true", help="Do not auto-open browser")
    serve_p.add_argument("--window", action="store_true", help="Open in a native desktop window (requires pywebview)")

    # `mixfix process input.flac -o output_dir`
    proc_p = sub.add_parser("process", help="Fix a single FLAC/WAV file from the CLI")
    proc_p.add_argument("input", type=Path, help="Path to input audio file (FLAC/WAV/MP3)")
    proc_p.add_argument("-o", "--out-dir", type=Path, default=Path("./mixfix_out"))
    proc_p.add_argument(
        "--preset",
        default="balanced",
        choices=list(PRESETS.keys()),
    )
    proc_p.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "bs_roformer", "dsp_fallback"],
    )

    args = parser.parse_args()

    if args.command == "process":
        print(f"Hardware: {detect_hardware()} | AI Separator: {has_audio_separator()}")
        cfg = MixConfig(preset=args.preset, separator_backend=args.backend)
        report, _, _ = process_audio_file(
            input_path=args.input,
            output_dir=args.out_dir,
            config=cfg,
            progress_cb=lambda stage, pct: print(f"  [{pct:3d}%] {stage}"),
        )
        print("\nDone! Output saved to:", args.out_dir / "fixed_master.flac")
        print(
            f"Before: {report.before.lufs} LUFS | Mud: {report.before.mud_ratio_db} dB | Width: {report.before.stereo_width}"
        )
        print(
            f"After:  {report.after.lufs} LUFS | Mud: {report.after.mud_ratio_db} dB | Width: {report.after.stereo_width}"
        )
        return

    # Default: launch local web studio
    host = getattr(args, "host", "127.0.0.1")
    port = getattr(args, "port", 8765)
    no_browser = getattr(args, "no_browser", False)
    use_window = getattr(args, "window", False)
    url = f"http://{host}:{port}"

    print(f"MixFix Local Studio starting at {url}")
    print(f"Hardware: {detect_hardware()} | AI Separator installed: {has_audio_separator()}")

    if use_window:
        try:
            import webview

            server_thread = threading.Thread(
                target=lambda: uvicorn.run(
                    "mixfix.server:app", host=host, port=port, log_level="warning"
                ),
                daemon=True,
            )
            server_thread.start()
            time.sleep(1.0)
            webview.create_window("MixFix — Local AI Mix Restorer", url, width=1280, height=840)
            webview.start()
            return
        except ImportError:
            print("pywebview not installed; opening in default browser instead.")

    if not no_browser:
        def _open() -> None:
            time.sleep(1.0)
            webbrowser.open(url)

        threading.Thread(target=_open, daemon=True).start()

    uvicorn.run("mixfix.server:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
