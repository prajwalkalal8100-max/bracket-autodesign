"""Command line: python -m autobracket run examples/bracket.toml"""
from __future__ import annotations

import argparse
import functools
import http.server
import threading
import time
import webbrowser
from pathlib import Path

from . import report, verify
from .config import load_problem
from .optimise import Design, Optimiser
from .record import Recorder


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _serve(folder: Path) -> str:
    handler = functools.partial(_Quiet, directory=str(folder))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"


def _line(d: Design) -> None:
    dims = "  ".join(f"{k}={v:5.2f}" for k, v in d.x.items())
    print(f"{d.n:3d} {d.stage:6s} {dims}  {d.mass:6.1f} g  {d.stress:6.1f} MPa  "
          f"{d.tip:.3f} mm  {'ok' if d.ok else 'FAIL'}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(prog="autobracket", description="Automated bracket design")
    ap.add_argument("command", choices=["run"])
    ap.add_argument("problem", type=Path, help="TOML file, see examples/bracket.toml")
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--max-evals", type=int, default=45, help="limit for the search stage")
    ap.add_argument("--live", action="store_true", help="watch the run in a browser")
    ap.add_argument("--verify", action="store_true", help="also run the accuracy checks")
    a = ap.parse_args()

    try:
        problem = load_problem(a.problem)
        rec = Recorder(problem, a.out)
        if a.live:
            url = _serve(a.out)
            print("Dashboard:", url)
            webbrowser.open(url)
        opt = Optimiser(problem, lambda d: (_line(d), rec.add(d)))
        best = opt.run(a.max_evals)
        rec.finish(best)
        report.write(problem, opt.history, best, a.out)
        if a.verify:
            (a.out / "verification.md").write_text(verify.as_markdown(problem, best.x),
                                                   encoding="utf-8")
    except (OSError, ValueError, KeyError, RuntimeError) as e:      # SolverError included
        raise SystemExit(f"Error: {e}")
    print(f"\nFinal design: {best.mass:.0f} g "
          f"({100 * (1 - best.mass / opt.history[0].mass):.0f}% lighter). Files are in {a.out}")
    if a.live:
        print("The dashboard stays up. Press Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
