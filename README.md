# SmartFile Organizer

A lightweight Windows desktop application that automatically organizes files using customizable rules.

## Features

- Automatic file organization
- Background engine
- GUI-based controls
- Custom organization rules
- File history
- Safe file movement
- Rollback support
- IPC communication between GUI and background engine

## Requirements

- Python 3.11+
- Windows
- PySide6
- watchdog


## Installation

1. Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/SmartFileOrganizer.git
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

```bash
.venv\Scripts\activate
```

5. Install dependencies:

```bash
pip install -r requirements.txt
```


## Usage

Start the background engine:

```bash
python core/engine_server.py
```

Start the graphical interface in a separate terminal:

```bash
python -m gui.main_window
```

The graphical interface communicates with the background engine through IPC.

Closing the GUI does not stop the background engine.


## Project Structure

```text
SmartFileOrganizer/
│
├── core/           # Background engine, IPC and configuration management
├── data/           # Example configuration files
├── gui/            # Graphical user interface
├── monitoring/     # Folder monitoring
├── organizer/      # File organization and rule engine
├── tests/          # Unit, integration and manual tests
│
├── config.py
├── main.py
├── inspect_history.py
├── requirements.txt
└── README.md

## License

Coming soon.