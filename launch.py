"""Windows demo entry point. Only open a browser after this server starts."""
import os
import threading
import time
import webbrowser

import uvicorn


if __name__ == "__main__":
    server = uvicorn.Server(uvicorn.Config("server:app", host="127.0.0.1", port=8000))

    def show():
        while not server.started:
            time.sleep(0.2)
        webbrowser.open("http://127.0.0.1:8000/ops.html")

    if not os.getenv("LAB_NO_BROWSER"):
        threading.Thread(target=show, daemon=True).start()
    server.run()
