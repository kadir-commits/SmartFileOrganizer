from gui.engine_client import EngineClient


client = EngineClient()

try:
    client.connect()

    operations = client.get_operations(
        limit=10,
        source_folder=r"C:\Users\abdul\Desktop\test"
    )

    print(f"Toplam operasyon: {len(operations)}")

    for operation in operations:
        print("\n------------------------------")
        print("ID:", operation["operation_id"])
        print("Durum:", operation["status"])
        print("Dosya sayısı:", operation["successful_count"])
        print("Geri alınan:", operation["rolled_back_count"])
        print("Geri alınabilir:", operation["rollback_available"])

finally:
    client.close()