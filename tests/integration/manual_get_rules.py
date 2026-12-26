from gui.engine_client import EngineClient


client = EngineClient()

try:
    client.connect()

    rules = client.get_rules()

    print("SUNUCUDAN GELEN KURALLAR:")

    for rule in rules:
        print(rule)

finally:
    client.close()