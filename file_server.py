from flask import Flask, send_from_directory, abort
from pathlib import Path
import os

app = Flask(__name__)

# Base directory to serve files from (default: storage/ next to this file)
BASE_DIR = Path(os.getenv('LOCAL_AUDIO_DIR', Path(__file__).resolve().parent / 'storage'))

@app.route('/<hub_id>/<device_id>/<path:filename>')
def serve_file(hub_id, device_id, filename):
    directory = BASE_DIR / hub_id / device_id
    if not directory.exists():
        abort(404)
    return send_from_directory(directory, filename)

if __name__ == '__main__':
    host = os.getenv('LOCAL_FILE_SERVER_HOST', '0.0.0.0')
    port = int(os.getenv('LOCAL_FILE_SERVER_PORT', 8080))
    debug = os.getenv('FLASK_DEBUG', 'False').lower() in ('1', 'true')
    app.run(host=host, port=port, debug=debug)
