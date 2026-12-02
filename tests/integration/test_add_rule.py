from gui.engine_client import EngineClient


client = EngineClient()

try:
    client.connect()

    rule = client.add_rule(
        name="PDF Dosyalari",
        keywords=["pdf", "belge"],
        target_folder="PDFler"
    )

    print("EKLENEN KURAL:")
    print(rule)

finally:
    client.close()