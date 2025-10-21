import subprocess
import os
import shlex

# -----------------------------
# List Cron Jobs
# -----------------------------
def list_cron_jobs():
    """
    Return the current user's cron jobs as a list of lines.
    Returns an empty list if no cron jobs exist.
    """
    try:
        result = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=False)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().splitlines()
        return []
    except Exception:
        return []

# -----------------------------
# Add Cron Job
# -----------------------------
def add_cron_job(root_dir, module_path, interval_days=3, time_hour=9, time_minute=0,
                 as_module=True, params=None):
    """
    Add a cron job for a Python module or script with optional parameters.

    Each cron job is uniquely identified by its --title parameter.
    """
    python_exec = subprocess.getoutput("which python3").strip()
    cron_schedule = f"{time_minute} {time_hour} */{interval_days} * *"
    log_file = os.path.expanduser("~/cron_log.txt")

    # Build params string
    params_str = ""
    title_identifier = None
    if params:
        params_str = " " + " ".join(shlex.quote(str(p)) for p in params)
        # Extract the --title value to uniquely identify this cron job
        if "--title" in params:
            title_index = params.index("--title") + 1
            title_identifier = shlex.quote(str(params[title_index]))

    # Construct the cron command
    if as_module:
        cron_command = f"{cron_schedule} cd {root_dir} && {python_exec} -m {module_path}{params_str} >> {log_file} 2>&1"
    else:
        cron_command = f"{cron_schedule} cd {root_dir} && {python_exec} {module_path}{params_str} >> {log_file} 2>&1"

    # Check for existing cron jobs with same module + title
    existing_crons = list_cron_jobs()
    if title_identifier and any(module_path in line and title_identifier in line for line in existing_crons):
        print(f"✅ Cron job for '{module_path}' with title {title_identifier} already exists. Skipping.")
        return

    updated_crons = "\n".join(existing_crons + [cron_command]).strip() + "\n"
    subprocess.run(f'(echo "{updated_crons}") | crontab -', shell=True, check=True)

    print(f"🕐 Added cron job for '{module_path}' with title {title_identifier}")
    print(f"   ↳ Runs every {interval_days} days at {time_hour:02d}:{time_minute:02d}")

# -----------------------------
# Remove Cron Job
# -----------------------------
def remove_cron_job(module_path, title):
    """
    Remove cron jobs containing both the specific module path and --title parameter.

    Args:
        module_path (str): Python module path, e.g., "src.workflows.response_collection_workflow"
        title (str): Value of the --title parameter, e.g., "Nepal"
    """
    existing_crons = list_cron_jobs()
    title_identifier = shlex.quote(str(title))

    # Keep only lines that do NOT match both module path and title
    filtered_crons = [
        line for line in existing_crons
        if module_path not in line or title_identifier not in line
    ]

    updated_crons = "\n".join(filtered_crons) + "\n" if filtered_crons else ""

    if updated_crons:
        subprocess.run(f'(echo "{updated_crons}") | crontab -', shell=True, check=True)
        print(f"🗑️ Removed cron job(s) for module '{module_path}' with title '{title}'")
    else:
        # If all jobs removed, clear crontab
        subprocess.run("crontab -r", shell=True, check=True)
        print(f"🗑️ Removed all cron jobs containing module '{module_path}' and title '{title}'")

# -----------------------------
# Clear All Cron Jobs
# -----------------------------
def clear_all_cron_jobs(confirm=False):
    """
    Remove all cron jobs (use with caution).

    Args:
        confirm (bool): Must be True to actually clear all cron jobs.
    """
    if confirm:
        subprocess.run("crontab -r", shell=True, check=True)
        print("⚠️ All cron jobs cleared!")
    else:
        print("❌ Confirmation required: clear_all_cron_jobs(confirm=True)")

# -----------------------------
# Print Cron Jobs
# -----------------------------
def print_cron_jobs():
    """Print current user's cron jobs."""
    jobs = list_cron_jobs()
    if not jobs:
        print("📭 No cron jobs found.")
        return
    print("📋 Current cron jobs:")
    for line in jobs:
        print(f"  {line}")
