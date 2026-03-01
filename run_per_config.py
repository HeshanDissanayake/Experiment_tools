#!/usr/bin/env python3

import json
import sys
import subprocess
import shlex

JSON_HINT = """
Expected JSON on stdin:
{
  "configs": [
    { "KEY": value, "KEY": value, ... },
    { "KEY": value, "KEY": value, ... }
  ],
  "excluded": ["KEY", ...]   // optional
}
"""

def usage():
    print(
        "Usage:\n"
        "  python3 run_per_config.py <script.sh> <KEY1> <KEY2> ... [-a <value>] ...\n"
        "  Use -a to pass additional static arguments (not from config keys)\n"
        + JSON_HINT,
        file=sys.stderr,
    )
    sys.exit(1)

def main():
    if len(sys.argv) < 3:
        usage()

    script = sys.argv[1]
    args = sys.argv[2:]
    
    # Separate keys and additional arguments
    arg_keys = []
    additional_args = []
    i = 0
    while i < len(args):
        if args[i] == "-a":
            if i + 1 >= len(args):
                print("Error: -a requires a value", file=sys.stderr)
                sys.exit(1)
            additional_args.append(args[i + 1])
            i += 2
        else:
            arg_keys.append(args[i])
            i += 1

    # Read JSON from stdin
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        print(f"Failed to parse JSON from stdin: {e}", file=sys.stderr)
        print(JSON_HINT, file=sys.stderr)
        sys.exit(1)

    configs = data.get("configs")
    excluded = set(data.get("excluded", []))

    if not isinstance(configs, list):
        print("Invalid JSON: missing or invalid 'configs' list", file=sys.stderr)
        print(JSON_HINT, file=sys.stderr)
        sys.exit(1)

    for idx, cfg in enumerate(configs, start=1):
        if not isinstance(cfg, dict):
            print(f"Config {idx} is not an object", file=sys.stderr)
            sys.exit(1)

        # Detect script type and use appropriate interpreter
        if script.endswith(".expect"):
            cmd = ["expect", script]
        elif script.endswith(".py"):
            cmd = ["python3", script]
        else:
            cmd = ["bash", script]

        for key in arg_keys:
            if key in excluded:
                continue

            if key not in cfg:
                print(f"Missing key '{key}' in config {idx}", file=sys.stderr)
                sys.exit(1)

            cmd.append(str(cfg[key]))
        
        # Append additional static arguments
        cmd.extend(additional_args)

        print(f"\n[{idx}/{len(configs)}] Executing:")
        print(" ", " ".join(shlex.quote(c) for c in cmd))

        try:
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError as e:
            print(f"Command failed with exit code {e.returncode}", file=sys.stderr)
            sys.exit(e.returncode)

if __name__ == "__main__":
    main()
