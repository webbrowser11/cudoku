#!/usr/bin/env python3
"""Clingo Sudoku generator with durable progress and resource logging."""

import argparse
import hashlib
import logging
import os
import re
import signal
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import clingo


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "boards"
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "generator.log"
BOARD_LOG = LOG_DIR / "boards.csv"

STOP_REQUESTED = False


def request_stop(signum, frame):
    """Ask the generation loop to stop after its current board."""
    global STOP_REQUESTED
    STOP_REQUESTED = True


def timestamp():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def cpu_temperature_c():
    """Read a Linux thermal sensor; return None if no readable sensor exists."""
    thermal_root = Path("/sys/class/thermal")
    candidates = []

    try:
        for temp_path in thermal_root.glob("thermal_zone*/temp"):
            try:
                raw = int(temp_path.read_text().strip())
                zone_type_path = temp_path.parent / "type"
                zone_type = (
                    zone_type_path.read_text().strip().lower()
                    if zone_type_path.exists()
                    else ""
                )
                # Prefer a sensor explicitly named CPU or SoC.
                priority = 0 if ("cpu" in zone_type or "soc" in zone_type) else 1
                value = raw / 1000.0 if abs(raw) > 1000 else float(raw)
                candidates.append((priority, value))
            except (OSError, ValueError):
                continue
    except OSError:
        pass

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def memory_rss_mb():
    """Return this process's resident memory from procfs, if available."""
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024, 1)
    except (OSError, ValueError, IndexError):
        pass
    return None


def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("sudoku_generator")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)
    logger.addHandler(console_handler)
    return logger


def next_board_number(output_dir):
    """Continue numbering after the highest existing sudoku_N.lp file."""
    highest = 0
    pattern = re.compile(r"^sudoku_(\d+)\.lp$")

    if output_dir.exists():
        with os.scandir(output_dir) as entries:
            for entry in entries:
                match = pattern.match(entry.name)
                if match and entry.is_file(follow_symlinks=False):
                    highest = max(highest, int(match.group(1)))

    return highest + 1


def fingerprint_atoms(atoms):
    """Compact duplicate key instead of retaining 81 Python strings per board."""
    payload = "\n".join(str(atom) for atom in atoms).encode("utf-8")
    return hashlib.blake2b(payload, digest_size=16).digest()


def write_board(filepath, board_number, atoms):
    """Write to a temporary file, then atomically publish the completed board."""
    temp_path = filepath.with_suffix(filepath.suffix + ".tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        file.write(
            f"% Generated Sudoku #{board_number}\n"
            "% in(Row, Col, Num) for each given number\n"
            "#show in/3.\n\n"
        )

        for atom in atoms:
            r, c, n = [arg.number for arg in atom.arguments]
            file.write(f"in({r},{c},{n}).\n")

        file.flush()
        os.fsync(file.fileno())

    os.replace(temp_path, filepath)


def prepare_board_csv():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    new_file = not BOARD_LOG.exists() or BOARD_LOG.stat().st_size == 0

    csv_file = BOARD_LOG.open("a", encoding="utf-8", buffering=1)
    if new_file:
        csv_file.write(
            "timestamp_local,board_number,generation_seconds,"
            "cpu_temperature_c,process_rss_mb,random_seed,filename\n"
        )
        csv_file.flush()
        os.fsync(csv_file.fileno())
    return csv_file


def generate(multiple=1):
    global STOP_REQUESTED

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    logger = setup_logging()
    board_log = prepare_board_csv()

    generated_this_run = 0
    duplicates = 0
    seen = set()
    board_number = next_board_number(OUTPUT_DIR)
    run_started = time.monotonic()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    logger.info("========== GENERATION RUN START ==========")
    logger.info("Requested new boards: %s", f"{multiple:,}")
    logger.info("Output directory: %s", OUTPUT_DIR)
    logger.info("Next board number: %s", f"{board_number:,}")
    logger.info("Python: %s", sys.version.replace("\n", " "))
    logger.info("Clingo: %s", getattr(clingo, "__version__", "unknown"))
    logger.info("Initial CPU temperature: %s C", cpu_temperature_c())
    logger.info("Initial process RSS: %s MB", memory_rss_mb())

    try:
        while generated_this_run < multiple and not STOP_REQUESTED:
            attempt_started = time.monotonic()
            seed = __import__("random").randint(1, 2147483647)

            try:
                ctl = clingo.Control([
                    "--models=1",
                    "--rand-freq=1",
                    f"--seed={seed}",
                ])
                ctl.load(str(BASE_DIR / "sudoku_generator.lp"))
                ctl.ground([("base", [])])

                with ctl.solve(yield_=True) as handle:
                    model = next(iter(handle), None)

                    if model is None:
                        result = handle.get()
                        logger.error(
                            "Clingo returned no model. result=%s seed=%s",
                            result, seed
                        )
                        break

                    atoms = list(model.symbols(shown=True))

                atoms.sort(
                    key=lambda atom: (
                        atom.arguments[0].number,
                        atom.arguments[1].number,
                    )
                )

                fingerprint = fingerprint_atoms(atoms)
                if fingerprint in seen:
                    duplicates += 1
                    if duplicates % 1000 == 0:
                        logger.info(
                            "Duplicate count=%s; latest attempt %.3fs",
                            duplicates, time.monotonic() - attempt_started
                        )
                    continue

                seen.add(fingerprint)

                filepath = OUTPUT_DIR / f"sudoku_{board_number:06d}.lp"
                write_board(filepath, board_number, atoms)

                elapsed = time.monotonic() - attempt_started
                temp_c = cpu_temperature_c()
                rss_mb = memory_rss_mb()
                created_at = timestamp()

                # One flushed CSV row per successfully saved board.
                board_log.write(
                    f'"{created_at}",{board_number},{elapsed:.6f},'
                    f'{"" if temp_c is None else f"{temp_c:.1f}"},'
                    f'{"" if rss_mb is None else rss_mb},'
                    f'{seed},"{filepath.name}"\n'
                )
                board_log.flush()

                generated_this_run += 1
                board_number += 1

                if generated_this_run % 100 == 0 or generated_this_run == multiple:
                    logger.info(
                        "Progress %s/%s | latest=%s | board_time=%.3fs | "
                        "CPU_temp=%s C | RSS=%s MB | duplicates=%s",
                        f"{generated_this_run:,}",
                        f"{multiple:,}",
                        filepath.name,
                        elapsed,
                        "unknown" if temp_c is None else f"{temp_c:.1f}",
                        "unknown" if rss_mb is None else rss_mb,
                        f"{duplicates:,}",
                    )

            except Exception:
                logger.exception(
                    "Unhandled error while generating board %s (seed=%s)",
                    board_number, seed
                )
                raise

        if STOP_REQUESTED:
            logger.warning("Stop requested; exiting cleanly after current board.")

    except KeyboardInterrupt:
        logger.warning("KeyboardInterrupt received.")

    except BaseException:
        logger.critical("Generator terminated by an exception:\n%s", traceback.format_exc())
        raise

    finally:
        total_seconds = time.monotonic() - run_started
        logger.info("========== GENERATION RUN END ==========")
        logger.info("Boards generated this run: %s", f"{generated_this_run:,}")
        logger.info("Duplicates skipped: %s", f"{duplicates:,}")
        logger.info("Elapsed: %.2f seconds", total_seconds)
        logger.info("Last assigned board number: %s", f"{board_number - 1:,}")
        logger.info("Final CPU temperature: %s C", cpu_temperature_c())
        logger.info("Final process RSS: %s MB", memory_rss_mb())
        board_log.flush()
        board_log.close()

    return generated_this_run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Logged Clingo Sudoku generator")
    parser.add_argument(
        "--multiple",
        nargs="?",
        const=10,
        default=1,
        type=int,
        help="Number of additional unique puzzles to generate (default: 1)",
    )
    args = parser.parse_args()

    if args.multiple < 1:
        parser.error("--multiple must be at least 1")

    generate(args.multiple)
