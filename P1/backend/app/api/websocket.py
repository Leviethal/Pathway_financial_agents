import asyncio


class LiveConnections:
    """Fan-out with per-client bounded queues; a slow dashboard never blocks inference."""

    def __init__(self, queue_size: int = 100):
        self.queue_size = queue_size
        self.clients: set[asyncio.Queue] = set()

    async def connect(self, websocket):
        await websocket.accept()
        queue = asyncio.Queue(maxsize=self.queue_size)
        self.clients.add(queue)
        return queue

    def disconnect(self, queue):
        self.clients.discard(queue)

    def publish(self, event: dict) -> None:
        for queue in tuple(self.clients):
            if queue.full():
                try:
                    queue.get_nowait()
                    queue.task_done()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                continue


live_connections = LiveConnections()
