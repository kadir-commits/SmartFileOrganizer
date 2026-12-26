from pathlib import Path
from core.history_manager import read_operations

history_path = Path("data/history.jsonl")

operations = read_operations(
    history_path,
    limit=10
)

for operation in operations:
    print(operation)