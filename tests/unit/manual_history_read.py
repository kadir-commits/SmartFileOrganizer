from pathlib import Path

from core.history_manager import read_history_records


PROJECT_ROOT = Path(__file__).resolve().parents[2]

history_path = PROJECT_ROOT / "data" / "history.jsonl"

records = read_history_records(
    history_path,
    limit=10
)

print("Okunan kayıt sayısı:", len(records))

for record in records:
    print(
        record.get("timestamp"),
        record.get("event"),
        record.get("operation_id")
    )