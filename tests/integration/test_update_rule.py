from gui.engine_client import EngineClient


client = EngineClient()

try:
    client.connect()

    updated_rule = client.update_rule(
        rule_id="rule-python",
        changes={
            "name": "Python Projeleri",
            "target_folder": "PythonProjeleri"
        }
    )

    print("GÜNCELLENEN KURAL:")
    print(updated_rule)

    print("\nGÜNCEL KURAL LİSTESİ:")
    for rule in client.get_rules():
        print(rule)

finally:
    client.close()