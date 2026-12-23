
import clingo
import argparse
import time
from pathlib import Path


BASE_DIR = Path.cwd()
BOARD_DIR = BASE_DIR / "boards"
SOLVED_DIR = BASE_DIR / "solved"
SOLVER_FILE = BASE_DIR / "sudoku_solver.lp"


def solve_board(board_path):
    """Solve one Sudoku board using Clingo."""

    ctl = clingo.Control(["--models=1"])

    ctl.load(str(SOLVER_FILE))
    ctl.load(str(board_path))
    ctl.ground([("base", [])])

    solution = []

    def on_model(model):
        solution.extend(
            sorted(
                model.symbols(shown=True),
                key=lambda atom: (
                    atom.arguments[0].number,
                    atom.arguments[1].number
                )
            )
        )

    result = ctl.solve(on_model=on_model)

    if result.satisfiable:
        return solution

    return None


def save_solution(board_path, solution):
    """Save a completed Sudoku board."""

    SOLVED_DIR.mkdir(parents=True, exist_ok=True)

    output_path = SOLVED_DIR / board_path.name

    with output_path.open("w", encoding="utf-8") as file:
        file.write(
            f"% Solved: {board_path.name}\n"
            "% Complete Sudoku solution\n"
            "#show in/3.\n\n"
        )

        for atom in solution:
            r, c, n = [
                arg.number for arg in atom.arguments
            ]

            file.write(f"in({r},{c},{n}).\n")

    return output_path


def process_board(board_path):
    """Solve, save, and report one board."""

    start = time.perf_counter()

    try:
        solution = solve_board(board_path)
    except Exception as error:
        print(f"[ERROR] {board_path.name}: {error}")
        return "error"

    elapsed = time.perf_counter() - start

    if solution is None:
        print(
            f"[UNSOLVABLE] {board_path.name} "
            f"({elapsed:.3f}s)"
        )
        return "unsolvable"

    output = save_solution(board_path, solution)

    print(
        f"[SOLVED] {board_path.name} "
        f"-> {output} ({elapsed:.3f}s)"
    )

    return "solved"


def main():
    parser = argparse.ArgumentParser(
        description="Clingo Sudoku Batch Solver"
    )

    parser.add_argument(
        "board",
        nargs="?",
        help="Name or path of one Sudoku board"
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Solve every board in boards/"
    )

    args = parser.parse_args()

    if args.board and args.all:
        parser.error("Choose one board OR --all, not both")

    if not SOLVER_FILE.is_file():
        print(f"[ERROR] Missing solver: {SOLVER_FILE}")
        return

    if args.board:
        board_path = Path(args.board)

        if not board_path.is_absolute():
            if not board_path.exists():
                board_path = BOARD_DIR / board_path

        if not board_path.is_file():
            print(f"[ERROR] Board not found: {board_path}")
            return

        boards = [board_path]

    elif args.all:
        if not BOARD_DIR.is_dir():
            print("[ERROR] boards/ directory does not exist.")
            return

        boards = sorted(BOARD_DIR.glob("*.lp"))

    else:
        parser.print_help()
        return

    if not boards:
        print("[INFO] No Sudoku boards found.")
        return

    print("=" * 55)
    print("          CLINGO SUDOKU SOLVER")
    print("=" * 55)
    print(f"Boards found: {len(boards):,}")
    print(f"Output: {SOLVED_DIR}")
    print("-" * 55)

    total_start = time.perf_counter()

    stats = {
        "solved": 0,
        "unsolvable": 0,
        "error": 0
    }

    for index, board in enumerate(boards, start=1):
        status = process_board(board)

        stats[status] += 1

        if args.all and index % 100 == 0:
            print(
                f"\nProgress: {index:,}/{len(boards):,}\n"
            )

    total_time = time.perf_counter() - total_start

    print("\n" + "=" * 55)
    print("                  SUMMARY")
    print("=" * 55)
    print(f"Total boards:  {len(boards):,}")
    print(f"Solved:        {stats['solved']:,}")
    print(f"Unsolvable:    {stats['unsolvable']:,}")
    print(f"Errors:        {stats['error']:,}")
    print(f"Total time:    {total_time:.2f} seconds")
    print("=" * 55)


if __name__ == "__main__":
    main()
