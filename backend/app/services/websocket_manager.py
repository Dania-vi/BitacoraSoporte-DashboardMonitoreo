# Importamos WebSocket para administrar las conexiones de los clientes.
from fastapi import WebSocket


# Esta clase administra los navegadores conectados al sistema.
class ConnectionManager:

    def __init__(self):
        # Guarda las conexiones WebSocket activas.
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        # Acepta la conexión del navegador.
        await websocket.accept()

        # Agrega la conexión a la lista de clientes activos.
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        # Elimina la conexión cuando el cliente se desconecta.
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        # Guarda temporalmente las conexiones que fallen.
        conexiones_fallidas = []

        # Envía el mensaje a todos los navegadores conectados.
        for connection in self.active_connections:
            try:
                await connection.send_json(message)

            except Exception:
                # Si una conexión falla, se elimina posteriormente.
                conexiones_fallidas.append(connection)

        # Limpia las conexiones que ya no están disponibles.
        for connection in conexiones_fallidas:
            self.disconnect(connection)


# Creamos una instancia única para utilizarla desde el backend.
manager = ConnectionManager()
