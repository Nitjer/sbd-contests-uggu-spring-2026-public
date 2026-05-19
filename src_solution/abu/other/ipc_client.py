import multiprocessing


class IPCClient:
    def __init__(self, in_queue: multiprocessing.Queue,
                 out_queue: multiprocessing.Queue):
        self.in_queue = in_queue
        self.out_queue = out_queue

    def send(self, msg: dict) -> dict:
        self.in_queue.put(msg)
        return self.out_queue.get()
