# N-Queens Visualizer

An interactive Python application that helps you understand how different algorithms solve the N-Queens problem.

This project was developed as part of an Artificial Intelligence course. It focuses on visualizing the search process, understanding different problem-solving methods, and comparing their performance.

## The N-Queens Problem

The goal is to place N queens on an N × N chessboard so that no two queens attack each other.

The problem is modeled as a Constraint Satisfaction Problem (CSP), where queens cannot share the same row, column, or diagonal.

## Algorithms

The application implements three different approaches:

### Backtracking

Places queens one row at a time and goes back whenever a placement leads to a dead end.

### Forward Checking with MRV

Removes invalid choices from the remaining domains and selects the variable with the fewest available values to make the search more efficient.

### Genetic Algorithm

Uses a population of candidate solutions and improves them through selection, crossover, and mutation. The goal is to find a configuration with zero conflicts.

## Features

- Interactive chessboard visualization
- Adjustable board size from 4 to 12 queens
- Step-by-step visualization of all three algorithms
- Start, pause, resume, and reset controls
- Adjustable animation speed
- Real-time algorithm statistics
- Performance comparison
- CSV export of benchmark results
- Persian graphical user interface

## Technologies

- Python 3
- Tkinter
- Constraint Satisfaction Problems (CSP)
- Search and evolutionary algorithms

## Getting Started

### Requirements

- Python 3
- Tkinter

No additional third-party Python packages are required.

### Installation

Clone the repository:

```bash
git clone https://github.com/fereshtehmolaeipour/nqueens-visualizer.git
```

Open the project directory:

```bash
cd nqueens-visualizer
```

Run the application:

```bash
python main.py
```

On macOS or Linux, you may need to use:

```bash
python3 main.py
```

For more information about running the application on Windows, see the [Windows Guide](README_Windows.md).

## Performance Comparison

The following results were recorded for the 8-Queens problem on Windows during the project evaluation.

| Algorithm | Execution Time | Evaluations |
| --- | ---: | ---: |
| Backtracking | 9.30 ms | 876 |
| Forward Checking + MRV | 0.53 ms | 75 |
| Genetic Algorithm | 3.58 ms | 278 |

Forward Checking with MRV achieved the fastest execution time in this experiment.

Evaluation counts represent different operations in each algorithm and should not be compared directly. Execution times may also vary depending on hardware and runtime conditions.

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
└── README_Windows.md
```

| File | Description |
| --- | --- |
| main.py | Application entry point |
| ui.py | Graphical interface and visualization |
| solver.py | Backtracking solver |
| forward_checking.py | Forward Checking and MRV solver |
| genetic_algorithm.py | Genetic Algorithm implementation |
| benchmark.py | Performance measurement and comparison |

## Current Limitations

- The application supports board sizes from 4 to 12.
- The Genetic Algorithm does not guarantee a valid solution in every run.
- Memory consumption is not measured numerically.

## Future Improvements

- Support larger board sizes
- Add memory usage measurement
- Allow users to customize genetic algorithm parameters
- Add more search and optimization algorithms

## Author

Fereshteh Molaeipour

Developed as an academic project to explore artificial intelligence, constraint satisfaction, and algorithm visualization.
