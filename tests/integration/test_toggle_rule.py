from gui.engine_client import EngineClient


client = EngineClient()

try:
    client.connect()

    updated_rule = client.set_rule_enabled(
        rule_id="rule-python",
        enabled=False
    )

    print("GÜNCELLENEN KURAL:")
    print(updated_rule)

    print("\nTÜM KURALLAR:")
    for rule in client.get_rules():
        print(rule)

finally:
    client.close()