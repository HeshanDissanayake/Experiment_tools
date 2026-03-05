import sys
import json
import math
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
raw_combinations = [
    dict(zip(keys, combo))
    for combo in itertools.product(*values)
]

# Math functions available in formula expressions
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

# Resolve formula values (strings like "2*NR + MR") using other keys as variables.
# A formula is any value that is a string rather than a number.
def resolve_formulas(combo):
    """Evaluate string values as arithmetic expressions referencing other keys."""
    resolved = dict(combo)
    max_passes = len(resolved)  # at most N passes for chained dependencies
    for _ in range(max_passes):
        unresolved = {k for k, v in resolved.items() if isinstance(v, str)}
        if not unresolved:
            break
        # context = all already-resolved (numeric) values + math helpers
        context = {k: v for k, v in resolved.items() if not isinstance(v, str)}
        progress = False
        for k in list(unresolved):
            try:
                val = eval(resolved[k], _FORMULA_BUILTINS, context)
                resolved[k] = int(val) if isinstance(val, float) and val == int(val) else val
                progress = True
            except NameError:
                # dependency not yet resolved, try next pass
                continue
        if not progress:
            still = {k: resolved[k] for k in unresolved if isinstance(resolved[k], str)}
            raise ValueError(f"Cannot resolve formulas (circular or unknown refs): {still}")
    return resolved

combinations = [resolve_formulas(c) for c in raw_combinations]

# De-duplicate (formulas may produce identical combos from different raw combos)
seen = set()
unique_combinations = []
for c in combinations:
    key = tuple(sorted(c.items()))
    if key not in seen:
        seen.add(key)
        unique_combinations.append(c)
combinations = unique_combinations

# Output
output = {
    "total": str(len(combinations)),
    **filter_info,
    "configs": combinations
}

print(json.dumps(output, indent=2))
