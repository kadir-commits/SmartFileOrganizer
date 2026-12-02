
from core.ipc import IPCClient


client = IPCClient()

try:
    client.connect()

    client.send({
        "command": "update_rule",
        "rule_id": "rule-deneme",
        "changes": {
    "target_folder": "CanliDeneme"
}
    })

    response = client.receive()

    print("SUNUCU YANITI:")
    print(response)

finally:
    client.close()
