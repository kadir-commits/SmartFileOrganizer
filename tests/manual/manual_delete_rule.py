from gui.engine_client import EngineClient


client = EngineClient()

try:
    client.connect()
    deleted_rule = client.delete_rule(
        "d818c355-82b2-4e91-83c4-ce56a9b7b854"
    )

    print("SİLİNEN KURAL:")
    print(deleted_rule)

    print("\nGÜNCEL KURALLAR:")
    for rule in client.get_rules():
        print(rule)

finally:
    client.close()