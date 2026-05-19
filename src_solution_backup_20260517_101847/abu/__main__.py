import multiprocessing
import uvicorn
from abu.tcb.security_monitor import monitor_loop
from abu.other.app import create_app

if __name__ == "__main__":
    req_queue = multiprocessing.Queue()
    resp_queue = multiprocessing.Queue()
    monitor_process = multiprocessing.Process(
        target=monitor_loop, args=(
                req_queue, 
                resp_queue
            )
        )
    monitor_process.start()
    app = create_app(req_queue, resp_queue)
    uvicorn.run(app, host="0.0.0.0", port=8081)
    