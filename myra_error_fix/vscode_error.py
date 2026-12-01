import os
import traceback
from datetime import datetime

# Simple error reporting helper used by agent to save and format exceptions
ERROR_LOG = os.path.join(os.path.dirname(__file__), "error_reports.log")


def _timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def report_error(exc: Exception, context: str = None) -> str:
    """Record an exception to the error log and return a formatted summary.

    This is intentionally lightweight and avoids raising further exceptions.
    """
    try:
        ctx = f"[{context}] " if context else ""
        header = f"{_timestamp()} {ctx}{type(exc).__name__}: {str(exc)}\n"
        tb = traceback.format_exc()
        payload = header + tb + "\n"

        # Ensure directory exists (it should) and append to log
        try:
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(payload)
        except Exception:
            # If file write fails, fallback to printing
            print("[vscode_error] Could not write error log; printing instead")
            print(payload)

        return header + tb
    except Exception as e:
        # Last-resort fallback
        try:
            print("[vscode_error] Fatal error while reporting error:", e)
        except Exception:
            pass
        return str(exc)


def format_exception(exc: Exception) -> str:
    """Return a single-line formatted exception summary."""
    return f"{type(exc).__name__}: {str(exc)}"


def analyze_and_fix(trace_text: str) -> str:
    """Analyze a Python traceback or error text and attempt safe, conservative fixes.

    Current heuristics implemented:
    - NameError: name 'X' is not defined -> search repo for candidate 'X_v3' or similar and insert a safe alias
    - ImportError / ModuleNotFoundError -> record suggestion to install package (no auto-install)

    Returns a human-readable summary of actions taken.
    """
    try:
        if not trace_text or len(trace_text.strip()) == 0:
            return "No text to analyze."

        repo_root = os.path.dirname(os.path.dirname(__file__))

        # Save full trace to log
        try:
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(f"{_timestamp()} ANALYZE_AND_FIX INPUT:\n")
                f.write(trace_text + "\n\n")
        except Exception:
            pass

        # Detect NameError
        import re
        m = re.search(r"NameError: name '([A-Za-z_][A-Za-z0-9_]*)' is not defined", trace_text)
        if m:
            missing = m.group(1)
            # Try to find candidate definitions in repo
            candidates = []
            for root, dirs, files in os.walk(repo_root):
                # skip venv / .git folds
                if any(part.startswith('.') or part in ('venv', 'env', '__pycache__') for part in root.split(os.sep)):
                    continue
                for fn in files:
                    if not fn.endswith('.py'):
                        continue
                    path = os.path.join(root, fn)
                    try:
                        with open(path, 'r', encoding='utf-8') as fh:
                            content = fh.read()
                    except Exception:
                        continue
                    # look for variants like missing + _v3 or missing + 'v3' or missing + 'V3'
                    for cand in (f"{missing}_v3", f"{missing}v3", f"{missing}V3", f"{missing}_v2"):
                        if re.search(r"\b" + re.escape(cand) + r"\b", content):
                            candidates.append((path, cand))
                    # also look for definitions of the missing name
                    if re.search(r"def\s+" + re.escape(missing) + r"\b|class\s+" + re.escape(missing) + r"\b|\b" + re.escape(missing) + r"\s*=", content):
                        candidates.append((path, missing))

            if not candidates:
                return f"Detected NameError for '{missing}' but no candidate symbol found in repository. Logged for manual review."

            # Pick first candidate
            target_path, candidate_name = candidates[0]

            # Try to locate the file mentioned in the traceback to patch; fallback to agent.py if not found
            tf_match = re.search(r"File \"([^\"]+)\", line (\d+)", trace_text)
            if tf_match:
                target_file = tf_match.group(1)
                if not os.path.isabs(target_file):
                    target_file = os.path.join(repo_root, target_file)
                if not os.path.exists(target_file):
                    target_file = os.path.join(repo_root, 'agent.py')
            else:
                target_file = os.path.join(repo_root, 'agent.py')

            # Make a safe backup and insert alias near top (after imports)
            try:
                with open(target_file, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
            except Exception as e:
                return f"Could not read target file {target_file}: {e}"

            backup = target_file + ".bak"
            try:
                with open(backup, 'w', encoding='utf-8') as f:
                    f.writelines(lines)
            except Exception:
                pass

            # Find insertion point after initial imports (first non-import line)
            insert_at = 0
            for i, ln in enumerate(lines[:200]):
                if ln.strip() == '':
                    continue
                if not (ln.lstrip().startswith('import ') or ln.lstrip().startswith('from ')):
                    insert_at = i
                    break

            # Build a safe loader snippet that loads the candidate symbol from the
            # file where it was found using importlib.util, assigns it to the
            # missing name if present, and never raises when executed.
            loader_snippet = f"""
# Auto-inserted by myra_error_fix.analyze_and_fix to provide '{missing}'
try:
    import importlib.util, importlib.machinery
    spec = importlib.util.spec_from_file_location('_autofix_{abs(hash(target_path))}', r'{target_path}')
    _autofix_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(_autofix_mod)
    {missing} = getattr(_autofix_mod, '{candidate_name}', None)
except Exception:
    try:
        {missing} = globals().get('{missing}', None)
    except Exception:
        {missing} = None

"""

            # Avoid duplicate insertion: search for marker or simple assignment
            if any('Auto-inserted by myra_error_fix.analyze_and_fix' in l for l in lines):
                return f"An auto-fix snippet already exists in {target_file}. No change made."

            new_lines = lines[:insert_at] + [loader_snippet] + lines[insert_at:]

            # Verify that the patched source compiles before writing
            try:
                compiled = compile(''.join(new_lines), target_file, 'exec')
            except Exception as e:
                return f"Patch would introduce syntax error: {e}"

            try:
                with open(target_file, 'w', encoding='utf-8') as f:
                    f.writelines(new_lines)
            except Exception as e:
                return f"Failed to write patch to {target_file}: {e}"

            msg = f"Inserted auto-loader in {os.path.relpath(target_file, repo_root)}: {missing} <- {os.path.relpath(target_path, repo_root)} (backup at {os.path.relpath(backup, repo_root)})"
            try:
                with open(ERROR_LOG, 'a', encoding='utf-8') as f:
                    f.write(_timestamp() + ' AUTO_FIX: ' + msg + "\n")
            except Exception:
                pass
            return msg

        # Detect ImportError / ModuleNotFoundError
        m2 = re.search(r"ModuleNotFoundError: No module named '([A-Za-z0-9_\-]+)'", trace_text)
        if m2:
            pkg = m2.group(1)
            return f"ModuleNotFoundError for '{pkg}'. Suggest: install package with 'pip install {pkg}' and re-run. No auto-install performed." 

        # Generic fallback: log and indicate nothing found
        return "No automatic fix rule matched. Traceback logged for manual inspection."
    except Exception as e:
        try:
            with open(ERROR_LOG, 'a', encoding='utf-8') as f:
                f.write(_timestamp() + ' ANALYZE_AND_FIX FAILED: ' + str(e) + "\n")
        except Exception:
            pass
        return f"analyze_and_fix failed: {e}"
