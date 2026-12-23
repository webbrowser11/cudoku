# Cudoku

A Sudoku generation and solving toolkit powered by **Clingo Answer Set Programming (ASP)** and Python.

Generate random Sudoku puzzles, solve individual boards, or batch-solve entire collections using declarative logic programming.

Inspired by CodeSlate's video on youtube "How to solve Sudoku in 3 lines of plain code"

## Features

- **Random Sudoku Generation** – Generate random 9×9 Sudoku puzzles.
- **Batch Generation** – Generate thousands or millions of puzzles automatically.
- **ASP-Based Solving** – Solve Sudoku puzzles using Clingo constraints.
- **Batch Solving** – Solve individual puzzles or entire directories.
- **Automatic Organization** – Generated boards and completed solutions are stored separately.
- **Lightweight** – Uses Python and Clingo.

## Requirements

- Python 3.10 or newer
- Clingo 5.8.3

Install Clingo:

```bash
python -m pip install clingo
```

On Linux:

```bash
python3 -m pip install clingo
```

## Sudoku Generation

Generate one random Sudoku puzzle:

```bash
python sudoku_generator.py
```

Generate multiple puzzles:

```bash
python sudoku_generator.py --multiple
```

Generate a specific number of puzzles:

```bash
python sudoku_generator.py --multiple 1000
```

Generated puzzles are automatically saved in the `boards/` directory.

The current generator selects between 24 and 40 given numbers per puzzle.

**Note:** Generated puzzles are guaranteed to have at least one solution, but uniqueness is not currently guaranteed.

## Sudoku Solving

### Solve one puzzle

```bash
python sudoku_batch_solver.py sudoku_000001.lp
```

### Solve every puzzle

```bash
python sudoku_batch_solver.py --all
```

Completed solutions are automatically saved in `solved/`.

Unsolvable boards and errors are reported in the terminal.

## Direct Clingo Usage

You can also use Clingo directly without the Python batch solver.

```bash
python -m clingo sudoku_solver.lp boards/sudoku_000001.lp
```

Limit the number of solutions:

```bash
python -m clingo sudoku_solver.lp boards/sudoku_000001.lp 2
```

## How It Works

The toolkit uses Answer Set Programming to represent Sudoku rules.

The solver enforces:

1. Exactly one number per cell.
2. No repeated numbers in any row.
3. No repeated numbers in any column.
4. No repeated numbers in any 3×3 box.

The generator creates a completed valid Sudoku grid and selects a subset of its values as puzzle clues.

Clingo handles the logical constraints and searches for satisfying assignments.

## Storage Considerations

Large puzzle collections can consume significant disk space.

Approximate estimates using plain-text puzzle files:

| Collection | Estimated storage |
|---|---:|
| 1 million | 450 MB |
| 10 million | 4.5 GB |
| 50 million | 22.5 GB |
| 100 million | 45 GB |

Actual storage depends on the number of clues and file formatting.

Generating millions of individual files can also introduce filesystem and storage-performance limitations.

---

**Built with Python and Clingo.**
