from gui.engine_client import EngineClient


client = EngineClient()

try:
    client.connect()

    records = client.get_history(limit=5)

    print("Son 5 geçmiş kaydı:")

    for record in records:
        print(
            record.get("event"),
            record.get("timestamp"),
            record.get("source_path", "")
        )

    print("\nTest başarılı!")

finally:
    client.close()