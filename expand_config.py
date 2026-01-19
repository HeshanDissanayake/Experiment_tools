import sys
import json
import itertools

if len(sys.argv) != 2:
    print("Usage: cat config.json | python3 expand.py '<exclude_items>'")
    sys.exit(1)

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

# Parse excluded parameters
exclude_items = set(
    item.strip() for item in sys.argv[1].split(",") if item.strip()
)

# Filter parameters
filtered_config = {
    k: v for k, v in config.items() if k not in exclude_items
}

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
    "excluded": list(exclude_items),
    "configs": combinations
}

print(json.dumps(output, indent=2))
