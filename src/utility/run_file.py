import subprocess
import sys
import os

def run_python_file(file_path: str, use_module: bool = False , params=[]):
    """
    Executes a Python script.

    Args:
        file_path (str): Path to the Python file or module.
        use_module (bool): If True, runs as a module with `-m`.
    """
    if use_module:
        # Remove .py extension if present
        module_path = file_path.replace(".py", "").replace("/", ".")
        cmd = [sys.executable, "-m", module_path]
        cmd.extend(params)
    else:
        # Absolute path to the Python file
        file_path = os.path.abspath(file_path)
        cmd = [sys.executable, file_path]

    try:
        subprocess.run(cmd, check=True)
        print(f"✅ Successfully ran: {file_path}")
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running {file_path}: {e}")