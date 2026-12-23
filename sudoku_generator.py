
import clingo
import random
import argparse
from pathlib import Path


def generate(multiple=1):
    # Create boards folder in current working directory
    output_dir = Path.cwd() / "boards"
    output_dir.mkdir(parents=True, exist_ok=True)

    generated = 0
    seen = set()

    print(f"Output directory: {output_dir.resolve()}")
    print(f"Generating {multiple} puzzle(s)...\n")

    while generated < multiple:
        seed = random.randint(1, 2147483647)

        ctl = clingo.Control([
            "--models=1",
            "--rand-freq=1",
            f"--seed={seed}"
        ])

        ctl.load("sudoku_generator.lp")
        ctl.ground([("base", [])])

        with ctl.solve(yield_=True) as handle:
            model = next(iter(handle), None)

            if model is None:
                print("ERROR: Could not generate a puzzle.")
                break

            atoms = model.symbols(shown=True)

            atoms = list(atoms)

            atoms.sort(
                key=lambda a: (
                    a.arguments[0].number,
                    a.arguments[1].number
                )
            )

            # Avoid saving duplicate puzzles
            fingerprint = tuple(str(a) for a in atoms)

            if fingerprint in seen:
                continue

            seen.add(fingerprint)

            generated += 1

            # Build puzzle file
            filename = f"sudoku_{generated:06d}.lp"
            filepath = output_dir / filename

            with filepath.open("w", encoding="utf-8") as file:
                file.write(
                    f"% Generated Sudoku #{generated}\n"
                    "% in(Row, Col, Num) for each given number\n"
                    "#show in/3.\n\n"
                )

                for atom in atoms:
                    r, c, n = [
                        arg.number for arg in atom.arguments
                    ]

                    file.write(f"in({r},{c},{n}).\n")

            if generated % 100 == 0 or generated == multiple:
                print(
                    f"Generated: {generated:,}/{multiple:,}"
                )

    print("\n================================")
    print(f"Generated {generated:,} puzzles.")
    print(f"Saved in: {output_dir.resolve()}")
    print("================================")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Random Sudoku Generator"
    )

    parser.add_argument(
        "--multiple",
        nargs="?",
        const=10,
        default=1,
        type=int,
        help="Generate multiple puzzles (default: 10)"
    )

    args = parser.parse_args()

    if args.multiple < 1:
        parser.error("--multiple must be at least 1")

    generate(args.multiple)
