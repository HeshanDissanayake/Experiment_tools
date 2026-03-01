# Role
You are an expert Python developer specializing in CLI tools, multiprocessing, and rich terminal interfaces (TUI).

# Task
Create a robust Python utility script (suggested name: `run_taks.py`) that acts as a test runner. It executes a target script (shell, python, or expect) multiple times with different parameter combinations derived from a JSON configuration file.

# Working Directory
The script will reside in: `Experiments/Experiment_tools`

# Input Specifications
The script must accept the following command-line arguments:
1.  `--config`: Path to a JSON configuration file.
2.  `--params`: A space-separated list of keys (strings) to read from the JSON.
3.  `--script`: The path to the executable to run (extensions will be .sh, .py, or .expect).
4.  `--parallel` (or `-p`): Optional flag. If set, run tasks in parallel using a process pool.
5.  `--log`: Optional. Log file path (default: `run_tasks.log`). Logs all executed commands with timestamps and status.
6.  `[args]`: Any remaining arguments should be passed as static arguments to the target script on every run.

# Configuration File Format
The JSON file contains keys mapping to lists of values. Here is a concrete example:
```json
{ 
    "L1_SIZE": [16, 32], 
    "L1_LW": [16, 32, 64],
    "L1_ASC": [2, 4, 8],

    "MC": [4096],
    "NC": [4096],
    "KC": [32, 64, 128, 256, 384],
    
    "MR": [4, 8, 16],
    "NR": [4, 8, 16],

    "N_start": [128],
    "N_end": [512],
    "N_step": [32]
}
```

# Functional Requirements

1.  **Configuration Parsing**
    *   Load the JSON file provided by `--config`.
    *   Select ONLY the keys provided in the `--params` CLI argument. Ignore others.
    *   Generate the Cartesian product (all possible combinations) of the values for those specific keys.

2.  **Command Construction**
    *   **Auto-detect interpreter**: Automatically run with `bash`, `python3`, or `expect` based on file extension.
    *   For each combination, construct a command line to invoke `--script`.
    *   Pass the parameters as flags to the script.
    *   Example: If the combination is `{"MC": 4096, "KC": 32}`, the command should look like:
        `./target_script.sh --MC 4096 --KC 32 [static_args]`

3.  **Execution**
    *   If `-p` is set, run these commands concurrently using a worker pool (e.g., `multiprocessing.Pool` or `concurrent.futures`).
    *   If `-p` is NOT set, run them sequentially.
    *   Capture the elapsed time for each run.
    *   **Error Handling**: Capture stderr and exit codes. Display detailed failure logs at the end of execution.
    *   **Logging**: Log formatted execution entries to the log file.

# UI Requirements (Critical)

The output must use the **`rich`** library to create a professional, static dashboard. Do **not** simply print scrolling log text.

1.  **Live Status Table**: Display a table showing currently active workers/tasks.
    *   **Static Slots**: The table should show valid fixed slots for each worker (based on max CPU or parallel setting).
    *   **States**: Slots should show "Idle", "Running", or "Running (New)".
    *   **Visual Cues**: Newly started tasks (Running < 3s) should flash (e.g., green background) to indicate activity.
    *   Columns: `Slot`, `PID`, `Status`, `Script Name`, `Current Params` (abbreviated if needed), `Elapsed Time`.
2.  **Progress**: Display a global progress bar indicating `Completed / Total Combinations`.
3.  **Visualization**: Ensure the interface updates dynamically in place without scrolling.
4.  **Summary**: When finished, print a brief summary of total time taken and successful/failed runs.
5.  **Failure Report**: Explicitly list all failed tasks with their parameters and error messages at the end.

# Example Usage
```bash
python run_per_config.py \
  --config ../spike-normal/experiment-1/config.json \
  --params MC KC L1_SIZE \
  --script ./run_simulation.sh \
  -p \
  -- --verbose
```

# Deliverables
1.  A single, well-documented Python script.
2.  A list of required dependencies (e.g., `pip install rich`).