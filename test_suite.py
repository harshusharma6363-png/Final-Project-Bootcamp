import os
import sys
import subprocess

# Ensure safe UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

passed_tests = 0
failed_tests = 0

# Backup original files if present
original_env = None
if os.path.exists(".env"):
    with open(".env", "r", encoding="utf-8") as f:
        original_env = f.read()

original_resume = None
if os.path.exists("resume.txt"):
    with open("resume.txt", "r", encoding="utf-8") as f:
        original_resume = f.read()

def run_test_case(name, setup_func, expected_outcome, extra_args=None, custom_env=None):
    global passed_tests, failed_tests
    print(f"\nEvaluating scenario: {name}")
    setup_func()
    try:
        env = os.environ.copy()
        if custom_env is not None:
            env = custom_env

        cmd = [sys.executable, "main.py"]
        if extra_args:
            cmd.extend(extra_args)

        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=10
        )
        print(f"Stdout output: {result.stdout.strip()}")
        if result.stderr:
            print(f"Stderr tracking: {result.stderr.strip()}")
        
        is_passed = expected_outcome(result)
        print(f"Status Outcome: {'PASSED' if is_passed else 'FAILED'}")
        if is_passed:
            passed_tests += 1
        else:
            failed_tests += 1
    except Exception as e:
        print(f"Execution failed tracking: {e}")
        failed_tests += 1

def reset_test_fixtures():
    with open(".env", "w", encoding="utf-8") as f:
        f.write("GEMINI_API_KEY=test_key_sample\nGEMINI_MODEL=gemini-3.6-flash\n")
    with open("resume.txt", "w", encoding="utf-8") as f:
        f.write("Name: Test\nHeadline: Eng\nProfessional Summary: Valid entry testing pipeline.\nSkills: Python\n")

def restore_original_files():
    if original_env is not None:
        with open(".env", "w", encoding="utf-8") as f:
            f.write(original_env)
    elif os.path.exists(".env"):
        os.remove(".env")

    if original_resume is not None:
        with open("resume.txt", "w", encoding="utf-8") as f:
            f.write(original_resume)
    elif os.path.exists("resume.txt"):
        os.remove("resume.txt")

print("### [Test Suite] Automated Test Verification Run\n")

# Test 1: Missing resume.txt when --input is provided
run_test_case(
    "Missing resume.txt (--input)",
    lambda: (reset_test_fixtures(), os.remove("resume.txt") if os.path.exists("resume.txt") else None),
    lambda res: ("not found" in res.stdout or res.returncode != 0),
    extra_args=["--input", "resume.txt"]
)

# Test 2: Empty or too short resume when --input is provided
run_test_case(
    "Empty or short resume (--input)",
    lambda: (reset_test_fixtures(), open("resume.txt", "w", encoding="utf-8").write("Name: short")),
    lambda res: ("too short" in res.stdout or "Validation Error" in res.stdout or res.returncode != 0),
    extra_args=["--input", "resume.txt"]
)

# Test 3: Missing API Key in name mode
def setup_missing_api_key():
    reset_test_fixtures()
    if os.path.exists(".env"):
        os.remove(".env")

isolated_env_no_key = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
run_test_case(
    "Missing API Key (--name)",
    setup_missing_api_key,
    lambda res: ("GEMINI_API_KEY" in res.stdout or res.returncode != 0),
    extra_args=["--name", "Test User"],
    custom_env=isolated_env_no_key
)

# Test 4: Mock mode execution
def run_mock_test():
    global passed_tests, failed_tests
    print("\nEvaluating scenario: Mock mode execution (--mock --name)")
    try:
        reset_test_fixtures()
        result = subprocess.run(
            [sys.executable, "main.py", "--mock", "--name", "Mock Developer"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10
        )
        print(f"Stdout output: {result.stdout.strip()}")
        is_passed = (result.returncode == 0 and os.path.exists("portfolio.html"))
        print(f"Status Outcome: {'PASSED' if is_passed else 'FAILED'}")
        if is_passed:
            passed_tests += 1
        else:
            failed_tests += 1
    except Exception as e:
        print(f"Execution failed tracking: {e}")
        failed_tests += 1

run_mock_test()

# Clean restore back to original state
restore_original_files()
print(f"\n[Summary] Total: {passed_tests + failed_tests} | Passed: {passed_tests} | Failed: {failed_tests}")
print("Testing sequence complete.")

if failed_tests > 0:
    sys.exit(1)
