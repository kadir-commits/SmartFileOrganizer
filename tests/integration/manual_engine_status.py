from core.ipc import IPCClient

client = IPCClient()

try:
    client.connect()

    client.send({
        "command": "status"
    })

    response = client.receive()

    print("MOTOR DURUMU:")
    print(response)

finally:
    client.close()