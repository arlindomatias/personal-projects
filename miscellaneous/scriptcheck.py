#!/usr/bin/env python3
"""Run a script, save a timestamped log and, optionally, measure performance.

The script does not need any change.

Usage:
    python scriptcheck.py my_script.py                 # log only
    python scriptcheck.py my_script.py --perf          # log + performance
    python scriptcheck.py my_script.py --args "data.csv --verbose"
    python scriptcheck.py my_analysis.R                # log only
    python scriptcheck.py my_script.py --perf --func my_function \\
        --make-input "lambda n: (list(range(n)),)"     # adds Big O estimate

Install (only for --perf):
    pip install line_profiler memray snakeviz numpy

Notes:
    - Results are saved in runs/<script>_<date>_<time>/
    - Without --perf the script runs once. With --perf it runs again several
      times, so avoid side effects (overwriting files, sending e-mails, etc.).
    - For R scripts, --perf measures only the total time.
    - For --func, protect the script with `if __name__ == "__main__":`,
      because the file is imported.
    - Memray supports Linux and macOS only.
"""

import argparse
import importlib.util
import io
import logging
import math
import os
import pstats
import shlex
import statistics
import subprocess
import sys
import time
import timeit
from datetime import datetime
from pathlib import Path

GROWTH = {
    "O(1)": lambda n: 0.0,
    "O(log n)": lambda n: math.log2(n),
    "O(n)": lambda n: n,
    "O(n log n)": lambda n: n * math.log2(n),
    "O(n^2)": lambda n: n**2,
    "O(n^3)": lambda n: n**3,
}


def run(command):
    """Run a command and return its stdout; raise RuntimeError on failure."""
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise RuntimeError(message[-1500:])
    return result.stdout


def time_script(command, runs):
    """Time the whole script, including interpreter startup."""
    times = timeit.repeat(
        lambda: run(command), number=1, repeat=runs
    )
    spread = statistics.stdev(times) if runs > 1 else 0.0
    return (
        f"mean {statistics.mean(times):.3f} s, std {spread:.3f} s, "
        f"min {min(times):.3f} s ({runs} runs, includes interpreter startup)"
    )


def profile_functions(target, out, top):
    """Find the functions with the highest internal time using cProfile."""
    prof = out / "cprofile.prof"
    run([sys.executable, "-m", "cProfile", "-o", str(prof), *target])
    buffer = io.StringIO()
    stats = pstats.Stats(str(prof), stream=buffer)
    stats.strip_dirs().sort_stats("tottime").print_stats(top)
    return buffer.getvalue().strip()


def profile_lines(target, out):
    """Time every line of every function defined in the script."""
    lprof = out / "lines.lprof"
    run([sys.executable, "-m", "kernprof", "-l", "-p", target[0],
         "-o", str(lprof), *target])
    return run([sys.executable, "-m", "line_profiler", "-z", str(lprof)]).strip()


def profile_memory(target, out):
    """Record allocations with Memray and create the flame graph."""
    binary = out / "memray.bin"
    memray = [sys.executable, "-m", "memray"]
    run([*memray, "run", "--force", "-o", str(binary), *target])
    run([*memray, "flamegraph", "--force",
         "-o", str(out / "memray_flamegraph.html"), str(binary)])
    return run([*memray, "stats", "-n", "5", str(binary)]).strip()


def load_function(script, name):
    """Import the script as a module and return one of its functions."""
    sys.path.insert(0, str(script.parent))
    spec = importlib.util.spec_from_file_location("scriptcheck_target", script)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return getattr(module, name)


def fit_error(sizes, times, growth):
    """Relative error of the best fit time = a + b * growth(n), b >= 0."""
    import numpy as np

    y = np.array(times)
    x = np.array([growth(n) for n in sizes], dtype=float)
    # Divide by y so that small and large sizes have the same weight.
    if not x.any():
        design = (1 / y)[:, None]
    else:
        design = np.column_stack([1 / y, x / x.max() / y])
    coef, *_ = np.linalg.lstsq(design, np.ones(len(y)), rcond=None)
    if len(coef) == 2 and coef[1] < 0:
        return math.inf
    return float(np.sqrt(np.mean((design @ coef - 1) ** 2)))


def estimate_big_o(script, name, make_input, sizes):
    """Time a function at growing sizes and find the closest growth class."""
    import numpy as np

    function = load_function(script, name)
    # The expression is typed by the user on their own command line.
    builder = eval(make_input, {"np": np, "math": math})
    times = []
    for n in sizes:
        arguments = builder(n)
        if not isinstance(arguments, tuple):
            arguments = (arguments,)
        timer = timeit.Timer(lambda: function(*arguments))
        loops, _ = timer.autorange()
        times.append(min(timer.repeat(repeat=3, number=loops)) / loops)

    slope = np.polyfit(np.log(sizes), np.log(times), 1)[0]
    errors = {k: fit_error(sizes, times, g) for k, g in GROWTH.items()}
    ranking = sorted(errors, key=errors.get)
    lines = [f"{'n':>10}  {'time (s)':>12}  {'x previous':>10}"]
    for i, (n, t) in enumerate(zip(sizes, times)):
        ratio = f"{t / times[i - 1]:.2f}" if i else "-"
        lines.append(f"{n:>10}  {t:>12.3e}  {ratio:>10}")
    lines += [
        "",
        f"Closest class: {ranking[0]} (second: {ranking[1]})",
        f"Log-log slope: {slope:.2f} (about 1 = linear, 2 = quadratic)",
        "This is an estimate for the tested sizes, not a proof. "
        "O(n) and O(n log n) are hard to tell apart.",
    ]
    return "\n".join(lines)


def setup_logging(log_file):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def run_logged(command):
    """Run the script once, logging every output line as it appears."""
    logging.info("START %s", shlex.join(command))
    logging.info("Folder: %s", Path.cwd())
    start = time.perf_counter()
    # Unbuffered output keeps the timestamp of each Python print correct.
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    try:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", env=env,
        )
    except OSError as error:
        logging.error("Could not start: %s", error)
        return 127
    try:
        for line in process.stdout:
            logging.info("  %s", line.rstrip())
        code = process.wait()
    except KeyboardInterrupt:
        process.terminate()
        process.wait()
        logging.warning("Interrupted by the user")
        code = 130
    logging.log(logging.INFO if code == 0 else logging.ERROR,
                "END exit code %s, %.2f s", code, time.perf_counter() - start)
    return code


def measure_performance(options, script, command, out):
    """Run every performance step and write report.md; return True if all ran."""
    steps = [("Wall time (timeit)", lambda: time_script(command, options.runs))]
    if script.suffix == ".py":
        target = command[1:]
        steps += [
            ("Functions (cProfile)",
             lambda: profile_functions(target, out, options.top)),
            ("Lines (line_profiler)", lambda: profile_lines(target, out)),
            ("Memory (Memray)", lambda: profile_memory(target, out)),
        ]
    else:
        logging.warning("Not a Python script: measuring only the total time")
    if options.func:
        steps.append((
            f"Big O estimate: {options.func}",
            lambda: estimate_big_o(
                script, options.func, options.make_input, options.sizes),
        ))

    report = [f"# Performance report: {script.name}"]
    success = True
    for title, step in steps:
        logging.info("PERF %s", title)
        try:
            text = step()
        except Exception as error:  # one failed tool must not stop the others
            success = False
            text = f"FAILED: {type(error).__name__}: {error}"
            logging.error("PERF %s failed: %s", title, error)
        report.append(f"## {title}\n\n```text\n{text}\n```")
    (out / "report.md").write_text("\n\n".join(report) + "\n", encoding="utf-8")
    return success


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Run a script with a log and optional performance report."
    )
    parser.add_argument("script", type=Path, help="Python or R script")
    parser.add_argument("--args", default="", help="arguments for the script")
    parser.add_argument("--out", type=Path, default=Path("runs"))
    perf = parser.add_argument_group("performance")
    perf.add_argument("--perf", action="store_true",
                      help="also measure performance")
    perf.add_argument("--runs", type=int, default=5, help="timing runs")
    perf.add_argument("--top", type=int, default=10, help="cProfile rows")
    perf.add_argument("--func", help="function for the Big O estimate")
    perf.add_argument("--make-input", metavar="EXPR",
                      help="'lambda n: (arg1, arg2)' for --func")
    perf.add_argument("--sizes", type=int, nargs="+",
                      default=[250, 500, 1000, 2000, 4000])
    perf.add_argument("--snakeviz", action="store_true",
                      help="open the cProfile result in the browser")
    options = parser.parse_args()
    suffix = options.script.suffix
    if not options.script.is_file():
        parser.error(f"script not found: {options.script}")
    if suffix not in (".py", ".R", ".r"):
        parser.error("the script must be a .py or .R file")
    if (options.func or options.snakeviz) and not options.perf:
        parser.error("--func and --snakeviz need --perf")
    if (options.func or options.snakeviz) and suffix != ".py":
        parser.error("--func and --snakeviz work only with Python scripts")
    if bool(options.func) != bool(options.make_input):
        parser.error("--func and --make-input must be used together")
    if options.runs < 1:
        parser.error("--runs must be at least 1")
    options.sizes = sorted(set(options.sizes))
    if len(options.sizes) < 4 or options.sizes[0] < 2:
        parser.error("--sizes needs at least 4 different values, all >= 2")
    return options


def main():
    options = parse_arguments()
    script = options.script.resolve()
    interpreter = sys.executable if script.suffix == ".py" else "Rscript"
    command = [interpreter, str(script), *shlex.split(options.args)]
    out = options.out / f"{script.stem}_{datetime.now():%Y%m%d_%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    setup_logging(out / "run.log")

    code = run_logged(command)
    if options.perf and code == 0:
        if not measure_performance(options, script, command, out):
            code = 1
        logging.info("Report: %s", out / "report.md")
    elif options.perf:
        logging.warning("Performance skipped because the script failed")
    logging.info("Files saved in: %s", out)

    prof = out / "cprofile.prof"
    if options.snakeviz and prof.exists():
        subprocess.run([sys.executable, "-m", "snakeviz", str(prof)])
    return code


if __name__ == "__main__":
    sys.exit(main())
