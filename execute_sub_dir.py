import subprocess
from pathlib import Path

# Path to the bash script you want to execute
bash_script = "/home/heshds/working_dir/BLIS-test/Experimants/flexicas/experiment-1/run.sh"  # replace with your script

# Make sure the bash script exists
if not Path(bash_script).is_file():
    raise FileNotFoundError(f"Bash script not found: {bash_script}")

def find_leaf_dirs(base_dir="."):
    """Recursively find all leaf directories (no subdirectories inside)."""
    leaf_dirs = []
    for path in Path(base_dir).rglob("*"):
        if path.is_dir():
            # If this directory has no subdirectories, it's a leaf
            if not any(p.is_dir() for p in path.iterdir()):
                leaf_dirs.append(path)
    return leaf_dirs

# Find all leaf directories
leaf_dirs = find_leaf_dirs()
print(f"Found {len(leaf_dirs)} leaf directories.")

# Execute the bash script in each leaf directory
for leaf in leaf_dirs:
    print(f"\n=== Running in {leaf} ===")
    try:
        result = subprocess.run(
            ["bash", bash_script],
            cwd=leaf,           # set working directory
            capture_output=True,
            text=True,
            check=True
        )
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print(f"Error in {leaf}:")
        print(e.stderr)
