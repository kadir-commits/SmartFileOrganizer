# Test organization

## Automated tests

Run the automated test suite from the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Pytest discovers only files named `test_*.py`. These files are intended to be
automated, repeatable tests and must not prompt for user input, connect to a
separately running desktop application, or mutate the user's real settings.

## Manual checks

Scripts named `manual_*.py` are interactive smoke tests. They are deliberately
excluded from pytest discovery. Some connect to the real SmartFile Organizer
engine or change its settings/rules. Run them directly and only against a
disposable test folder, after confirming that no other SmartFile Organizer
engine/server instance is using the named pipe.

Example:

```powershell
.\.venv\Scripts\python.exe tests\integration\manual_engine_auto_organize.py
```
