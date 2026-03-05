#!/usr/bin/env python3
import argparse
import json
import math
import itertools
import subprocess
import time
import sys
import os
import signal
import shlex
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import Manager
from datetime import datetime

try:
    from rich.console import Console
    from rich.live import Live
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
    from rich.layout import Layout
    from rich.panel import Panel
    from rich import box
    from rich.text import Text
except ImportError:
    print("Error: 'rich' library is required. Please install it using: pip install rich")
    sys.exit(1)

def parse_args():
    parser = argparse.ArgumentParser(description="Run tasks based on JSON configuration.")
    parser.add_argument('--config', required=True, help='Path to JSON configuration file.')
    parser.add_argument('--params', nargs='+', required=True, help='List of keys to read from JSON.')
    parser.add_argument('--script', required=True, help='Path to the executable script.')
    parser.add_argument('--parallel', '-p', action='store_true', help='Run tasks in parallel.')
    parser.add_argument('--log', default='run_tasks.log', help='Log file path.')
    parser.add_argument('--script_args', help='Additional arguments string to pass to the script.')
    parser.add_argument('static_args', nargs=argparse.REMAINDER, help='Static arguments passed to the script.')
    return parser.parse_args()

def load_config(config_path, params):
    try:
        with open(config_path, 'r') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: Config file '{config_path}' not found.")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"Error: Invalid JSON in '{config_path}'.")
        sys.exit(1)

    selected_params = {}
    for param in params:
        if param in data:
            selected_params[param] = data[param]
        else:
            print(f"Warning: Parameter '{param}' not found in config. Skipping.")

    if not selected_params:
        print("Error: No valid parameters selected.")
        sys.exit(1)

    keys = sorted(selected_params.keys())
    values = [selected_params[k] for k in keys]
    combinations = list(itertools.product(*values))

    # Resolve formula values (strings like "2*NR + MR") using other keys as variables
    _FORMULA_BUILTINS = {
        "__builtins__": {},
        "floor": math.floor,
        "ceil": math.ceil,
        "min": min,
        "max": max,
        "abs": abs,
        "round": round,
        "log2": math.log2,
        "log": math.log,
        "sqrt": math.sqrt,
        "pow": pow,
    }

    def resolve_formulas(combo_dict):
        resolved = dict(combo_dict)
        max_passes = len(resolved)
        for _ in range(max_passes):
            unresolved = {k for k, v in resolved.items() if isinstance(v, str)}
            if not unresolved:
                break
            context = {k: v for k, v in resolved.items() if not isinstance(v, str)}
            progress = False
            for k in list(unresolved):
                try:
                    val = eval(resolved[k], _FORMULA_BUILTINS, context)
                    resolved[k] = int(val) if isinstance(val, float) and val == int(val) else val
                    progress = True
                except NameError:
                    continue
            if not progress:
                still = {k: resolved[k] for k in unresolved if isinstance(resolved[k], str)}
                raise ValueError(f"Cannot resolve formulas (circular or unknown refs): {still}")
        return resolved

    # Build resolved combos and deduplicate
    seen = set()
    tasks = []
    for combo in combinations:
        raw = dict(zip(keys, combo))
        resolved = resolve_formulas(raw)

        dedup_key = tuple(sorted(resolved.items()))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        task_args = []
        param_desc_parts = []
        for k in keys:
            task_args.extend([f"--{k}", str(resolved[k])])
            param_desc_parts.append(f"{k}={resolved[k]}")
        
        tasks.append({
            'args': task_args,
            'desc': ", ".join(param_desc_parts)
        })
            
    return tasks

def get_interpreter_cmd(script_path):
    ext = os.path.splitext(script_path)[1]
    if ext == '.sh':
        return ['bash']
    elif ext == '.py':
        return ['python3']
    elif ext == '.expect':
        return ['expect']
    return []

def run_single_task(task_info, script_path, static_args, queue):
    """
    Executes a single task.
    """
    worker_id = os.getpid()
    interpreter = get_interpreter_cmd(script_path)
    cmd = interpreter + [script_path] + task_info['args'] + static_args
    cmd_str = " ".join(shlex.quote(c) for c in cmd)
    
    # Notify start
    queue.put({
        'type': 'start',
        'worker_id': worker_id,
        'desc': task_info['desc'],
        'start_time': time.time()
    })

    start_time = time.time()
    error_msg = None
    try:
        # Run subprocess. Capture output to avoid messy terminal execution
        result = subprocess.run(
            cmd, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE,
            text=True
        )
        success = result.returncode == 0
        if not success:
            error_msg = f"Return Code: {result.returncode}\nStderr: {result.stderr.strip()}"
    except Exception as e:
        success = False
        error_msg = f"Exception: {str(e)}"
    
    end_time = time.time()
    duration = end_time - start_time

    # Notify finish
    queue.put({
        'type': 'finish', 
        'worker_id': worker_id, 
        'success': success,
        'duration': duration,
        'desc': task_info['desc'],
        'error': error_msg,
        'command': cmd_str
    })
    
    return success

def generate_layout():
    layout = Layout()
    layout.split(
        Layout(name="header", size=3),
        Layout(name="main", ratio=1),
        Layout(name="footer", size=3)
    )
    return layout

def main():
    args = parse_args()

    # Handle static args (filtering out '--' if present at start of remainder)
    static_args = args.static_args
    if static_args and static_args[0] == '--':
        static_args = static_args[1:]

    if args.script_args:
        static_args = shlex.split(args.script_args) + static_args

    script_path = os.path.abspath(args.script)
    if not os.path.exists(script_path):
        print(f"Error: Script '{script_path}' not found.")
        sys.exit(1)
        
    tasks = load_config(args.config, args.params)
    total_tasks = len(tasks)
    
    console = Console()
    
    # Manager for IPC queue
    manager = Manager()
    queue = manager.Queue()

    # Determine max workers
    max_workers = os.cpu_count() if args.parallel else 1
    if not args.parallel:
        max_workers = 1

    # State tracking
    worker_pids = []
    worker_states = [{'status': 'Idle', 'desc': '-', 'start_time': 0, 'script': '-', 'pid': '-'} for _ in range(max_workers)]
    
    failed_tasks = []
    completed_count = 0
    failed_count = 0
    start_global = time.time()

    # Log file
    try:
        log_file = open(args.log, 'w')
    except IOError as e:
        print(f"Error opening log file: {e}")
        sys.exit(1)

    # Create layout elements
    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TextColumn("{task.fields[stats]}"),
    )
    task_id = progress.add_task("Running Jobs...", total=total_tasks, stats=f"[0/{total_tasks}]")

    def create_table():
        table = Table(box=box.ROUNDED, expand=True)
        table.add_column("Slot", style="dim", no_wrap=True, width=4)
        table.add_column("PID", style="cyan", no_wrap=True, width=8)
        table.add_column("Status", width=12)
        table.add_column("Script", style="magenta")
        table.add_column("Current Params", style="green")
        table.add_column("Elapsed", style="yellow", justify="right")
        
        current_time = time.time()
        
        for i in range(max_workers):
            state = worker_states[i]
            
            # Determine Row Style
            status_style = "dim"
            status_text = state['status']
            
            if state['status'] == 'Running':
                if current_time - state['start_time'] < 3.0:
                    status_style = "bold white on green" # Flash effect
                    status_text = "Running (New)"
                else:
                    status_style = "bold green"
            
            elapsed_str = "-"
            if state['status'] == 'Running':
                elapsed = current_time - state['start_time']
                elapsed_str = f"{elapsed:.1f}s"
            
            table.add_row(
                f"#{i}", 
                str(state['pid']),
                Text(status_text, style=status_style),
                state['script'], 
                state['desc'], 
                elapsed_str
            )
        return Panel(table, title=f"Worker Pool ({max_workers} Slots)", border_style="blue")
    
    layout = generate_layout()
    layout["header"].update(Panel(f"Task Runner - {total_tasks} Combinations", style="bold white on blue"))
    layout["footer"].update(progress)

    with Live(layout, refresh_per_second=4, console=console) as live:
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            full_params = [
                (task, script_path, static_args, queue) 
                for i, task in enumerate(tasks)
            ]
            
            # Submit all tasks
            futures = [
                executor.submit(run_single_task, *p) 
                for p in full_params
            ]

            # Monitor loop
            finished_futures = 0
            while finished_futures < total_tasks:
                while not queue.empty():
                    msg = queue.get()
                    
                    # Resolve worker slot
                    pid = msg['worker_id']
                    if pid not in worker_pids:
                        worker_pids.append(pid)
                    
                    try:
                        slot = worker_pids.index(pid)
                        # Handle case where more PIDs show up than max_workers (pool recycling)
                        slot = slot % max_workers 
                    except ValueError:
                        slot = 0 # Fallback

                    if msg['type'] == 'start':
                        worker_states[slot] = {
                            'status': 'Running',
                            'desc': msg['desc'],
                            'start_time': msg['start_time'],
                            'script': Path(script_path).name,
                            'pid': pid
                        }
                    elif msg['type'] == 'finish':
                        worker_states[slot]['status'] = 'Idle'
                        worker_states[slot]['desc'] = '-'
                        
                        finished_futures += 1
                        completed_count += 1
                        if not msg['success']:
                            failed_count += 1
                            failed_tasks.append((msg['desc'], msg.get('error', 'Unknown Error')))
                        
                        # Log command
                        if log_file:
                            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            status = "SUCCESS" if msg['success'] else "FAILED"
                            log_file.write(f"[{timestamp}] [{status}] {msg.get('command')}\n")
                            log_file.flush()

                        progress.update(
                            task_id, 
                            advance=0, # We rely on completed/total description or manual update
                            completed=completed_count,
                            stats=f"[{completed_count}/{total_tasks}] | Failures: {failed_count}"
                        )

                # Update UI
                layout["main"].update(create_table())
                time.sleep(0.1)
    
    end_global = time.time()
    if log_file:
        log_file.close()

    console.print(f"\n[bold green]Execution Complete![/bold green]")
    console.print(f"Total Time: {end_global - start_global:.2f}s")
    console.print(f"Successful: {completed_count - failed_count}")
    console.print(f"Failed:     {failed_count}")

    if failed_tasks:
        console.print("\n[bold red]Failed Tasks List:[/bold red]")
        for task, error in failed_tasks:
            console.print(f"  - {task}")
            console.print(f"    {error}", style="dim red")

if __name__ == "__main__":
    main()
