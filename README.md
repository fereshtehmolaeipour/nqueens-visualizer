# N-Queens Visualizer

**English** | [فارسی](README_FA.md)

An interactive Python application for exploring how different algorithms solve the N-Queens problem. Developed as part of an Artificial Intelligence course, it visualizes the search process and compares algorithm performance.

![Backtracking solution](screenshots/backtracking-solution.jpg)

## The N-Queens Problem

The goal is to place N queens on an N × N chessboard so that no two queens share a row, column, or diagonal. The problem is modeled as a Constraint Satisfaction Problem (CSP), with one variable per row and possible column positions as its domain.

## Algorithms

- **Backtracking:** Places queens one row at a time and revisits earlier choices when a dead end is reached.
- **Forward Checking + MRV:** Removes invalid values from remaining domains and selects the unassigned variable with the fewest available values.
- **Genetic Algorithm:** Evolves a population of candidate solutions through selection, crossover, and mutation, aiming for zero diagonal conflicts.

## Features

- Interactive chessboard for 4 to 12 queens
- Step-by-step visualization of all three algorithms
- Start, pause, resume, next-step, and reset controls
- Adjustable animation speed and event logs
- Genetic algorithm fitness chart
- Performance comparison and CSV export
- Persian graphical user interface

## Screenshots

The interface is currently in Persian. The following screenshots show a six-queen example.

### Main interface

![Main interface](screenshots/main-interface.jpg)

### Backtracking: conflict detection

![Backtracking conflict](screenshots/backtracking-conflict.jpg)

A conflicting placement is highlighted in red.

### Forward Checking + MRV

![Forward checking](screenshots/forward-checking-mrv.jpg)

Crosses indicate values removed from the remaining domains.

### Genetic Algorithm

![Genetic algorithm](screenshots/genetic-algorithm.jpg)

The fitness chart shows the best candidate reaching zero conflicts at generation 7 in this run.

### Performance comparison

![Performance comparison](screenshots/performance-comparison.webp)

The pictured version displays execution time, peak Python-object memory, CPU time, evaluation counts, success rates, and nodes or generations.

## Getting Started

Requires Python 3 with Tkinter available. No additional third-party Python packages are required for the previously reviewed version.

```bash
git clone https://github.com/fereshtehmolaeipour/nqueens-visualizer.git
cd nqueens-visualizer
python main.py
```

On macOS or Linux, use `python3 main.py` if needed. See the [Windows guide](README_Windows.md) for more details.

## Performance Comparison

Example results for N = 6, taken from the comparison screenshot above:

| Algorithm | Median time (ms) | Median evaluations | Median peak memory (KB) | Success |
| --- | ---: | ---: | ---: | --- |
| Backtracking | 11.93 | 171 | 5.5 | 7/7 |
| Forward Checking + MRV | 1.68 | 27 | 27.9 | 7/7 |
| Genetic Algorithm | 12.55 | 174.5 | 28.9 | 30/30 |

Forward Checking + MRV was fastest in this experiment, while Backtracking used the least reported peak memory. Evaluation counts represent different operations and are not directly comparable. Results depend on hardware, settings, and random seeds. Peak memory here refers to Python-object memory, not total system RAM usage.

The memory and CPU metrics are documented from the pictured application version; their availability in the repository source has not yet been independently verified.

## Project Structure

```text
nqueens-visualizer/
├── main.py
├── ui.py
├── solver.py
├── forward_checking.py
├── genetic_algorithm.py
├── benchmark.py
├── README.md
├── README_FA.md
├── README_Windows.md
└── screenshots/
```

| File | Purpose |
| --- | --- |
| `main.py` | Application entry point |
| `ui.py` | Graphical interface and visualization |
| `solver.py` | Backtracking solver |
| `forward_checking.py` | Forward Checking and MRV solver |
| `genetic_algorithm.py` | Genetic Algorithm solver |
| `benchmark.py` | Performance comparison |

## Limitations and Future Improvements

- Extend support beyond 12 queens.
- Add English language support to the interface.
- Explore additional genetic algorithm settings and optimization methods.
- Evaluate performance across larger board sizes.

The Genetic Algorithm does not guarantee a valid solution in every run.

## Author

Fereshteh Molaeipour
