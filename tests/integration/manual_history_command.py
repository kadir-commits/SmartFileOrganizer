from core.engine_server import EngineServer


server = EngineServer()

response = server.handle_command({
    "command": "history",
    "limit": 10
})

print("Sunucu yanıtı:")
print(response)

assert response["status"] == "success"

records = response["data"]["records"]

print("\nKayıt sayısı:", len(records))

for record in records:
    print(
        record.get("event"),
        record.get("timestamp")
    )