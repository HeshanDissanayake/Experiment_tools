import sys
import json
import itertools
import argparse

# Setup argument parser
parser = argparse.ArgumentParser(description="Expand config combinations from JSON on stdin.")
group = parser.add_mutually_exclusive_group(required=True)
group.add_argument('-i', '--include', type=str, help='Comma-separated list of keys to include.')
group.add_argument('-e', '--exclude', type=str, help='Comma-separated list of keys to exclude.')

args = parser.parse_args()

# Read JSON from stdin
input_data = sys.stdin.read().strip()
if not input_data:
    print("No JSON input provided on stdin")
    sys.exit(1)

# Parse JSON
try:
    config = json.loads(input_data)
except json.JSONDecodeError as e:
    print("Invalid input JSON:", e)
    sys.exit(1)

# Filter parameters
filter_info = {}
if args.include is not None:
    include_items = set(item.strip() for item in args.include.split(",") if item.strip())
    filtered_config = {k: v for k, v in config.items() if k in include_items}
    filter_info["included"] = list(include_items)
else:
    # args.exclude must be present due to required=True group
    exclude_items = set(item.strip() for item in args.exclude.split(",") if item.strip())
    filtered_config = {k: v for k, v in config.items() if k not in exclude_items}
    filter_info["excluded"] = list(exclude_items)

keys = list(filtered_config.keys())
values = [filtered_config[k] for k in keys]

# Generate combinations
combinations = [
    dict(zip(keys, combo))
    for combo in itertools.product(*values)
]

# Output
output = {
    "total": str(len(combinations)),
    **filter_info,
    "configs": combinations
}

print(json.dumps(output, indent=2))
