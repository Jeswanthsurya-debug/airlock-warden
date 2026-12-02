import os
from api.index import app
from flask import send_from_directory

PUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")

@app.get("/")
def home(): return send_from_directory(PUB, "index.html")

if __name__ == "__main__":
    print("Open http://localhost:3000")
    app.run(port=3000, debug=False)
