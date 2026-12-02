
import json
from pathlib import Path

path = Path("data/history_recovered.jsonl")

with path.open("r", encoding="utf-8") as file:
    records = [json.loads(line) for line in file if line.strip()]

for index, record in enumerate(records, start=1):

    if "timestamp" not in record:
        print(f"\nKAYIT {index}")
        print(json.dumps(record, indent=4, ensure_ascii=False))
