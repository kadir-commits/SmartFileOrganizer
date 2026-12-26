# SmartFile Organizer

A Windows desktop application that automatically organizes files using customizable rules. Built with Python and PySide6, SmartFile Organizer uses a separate background engine to monitor a selected folder and organize files without requiring the GUI to remain open.

## Features

- **Automatic File Organization:** Monitors a selected source folder and processes new files.
- **Background Engine:** Runs independently from the graphical interface.
- **Custom Rules:** Create, enable, disable, and delete rules with configurable keywords, priorities, and destination folders.
- **Rule Priorities:** Higher-priority rules are evaluated first. Keywords within a rule use OR matching.
- **Operation History:** View previous organization operations and their file-level results.
- **Rollback Support:** Restore files from completed organization operations when restoration is possible.
- **Rollback Protection:** Protect restored files from being automatically moved again when their path and content remain unchanged.
- **Safe File Movement:** Uses file verification and SHA-256 checks to help prevent incomplete or unsafe moves.
- **Background Communication:** GUI and engine communicate through Windows named-pipe IPC.
- **Windows Startup Integration:** Optional background startup configuration through the Settings page.

## Technology Stack

- Python 3.11+
- PySide6
- watchdog
- JSON / JSONL for configuration and operation history
- Windows named pipes for IPC
- pytest for automated tests

## Requirements

- Windows
- Python 3.11 or newer
- pip

## Installation

1. Clone the repository:

```bash
git clone https://github.com/kadir-commits/SmartFileOrganizer.git
```

2. Navigate to the project directory:

```bash
cd SmartFileOrganizer
```

3. Create a virtual environment:

```bash
python -m venv .venv
```

4. Activate the virtual environment:

```powershell
.venv\Scripts\Activate.ps1
```

5. Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

Start the graphical application from the project root:

```bash
python -m gui.main_window
```

The GUI manages the background EngineServer and establishes communication through IPC.

### Getting Started

1. Open the application.
2. Select the folder you want SmartFile Organizer to monitor.
3. Open the Rules page to create or configure custom organization rules.
4. Start the organizer from the Home page.
5. The background engine monitors the selected folder and processes new files according to the configured rules.

The GUI can be closed while the background engine continues running.

### Windows Startup

The Settings page provides an option to configure background startup when the Windows user session begins.

## Project Structure

```text
SmartFileOrganizer/
│
├── core/
│   ├── config_manager.py
│   ├── engine.py
│   ├── engine_launcher.py
│   ├── engine_server.py
│   ├── history_manager.py
│   ├── ipc.py
│   ├── ipc_auth.py
│   ├── paths.py
│   ├── process_lock.py
│   ├── rollback_protection.py
│   ├── rule_manager.py
│   ├── startup_manager.py
│   ├── startup_runner.py
│   └── task_manager.py
│
├── data/
│   ├── rules.example.json
│   └── settings.example.json
│
├── gui/
│   ├── components/
│   ├── pages/
│   ├── styles/
│   ├── engine_client.py
│   ├── main_window.py
│   └── startup_notice_dialog.py
│
├── monitoring/
│   ├── event_handler.py
│   └── folder_watcher.py
│
├── organizer/
│   ├── classifier.py
│   ├── file_mover.py
│   ├── file_validator.py
│   ├── rollback.py
│   ├── rule_engine.py
│   └── scanner.py
│
├── tests/
│   ├── integration/
│   ├── manual/
│   ├── unit/
│   └── README.md
│
├── pytest.ini
├── requirements.txt
├── LICENSE
└── README.md
```

## Testing

Automated tests are organized under the `tests/` directory.

Run the complete automated test suite from the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Interactive smoke tests are kept separate from automated pytest discovery and use the `manual_*.py` naming convention.

See [tests/README.md](tests/README.md) for testing guidelines.

## Data and Configuration

- `data/settings.json`: Application settings.
- `data/rules.json`: Custom organization rules.
- `data/history.jsonl`: Operation history.

Example configuration files are provided in the `data/` directory.

Runtime IPC and rollback-protection files are stored separately under the user's local application data directory.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
