from flask import Flask, session, render_template, request, jsonify, Response, redirect, url_for
# from scipy import io
from werkzeug.security import check_password_hash
import yaml
import os
from filelock import FileLock
import sys
from pathlib import Path
from functools import wraps
import cv2

PC_DEBUG = True


BASE_DIR = Path(__file__).resolve().parent
LIB_DIR = (BASE_DIR / "..").resolve()

sys.path.append(str(LIB_DIR))

# exit()
from lib.configuration import *
from lib.socket_helper import *

# Set username and password
USERNAME = 'admin'
PASSWORD_HASH = "scrypt:32768:8:1$J9y6LUQ1tUPuZY5D$82c25112902c25477c1dc22f1be5ab3d5bd61b7f0578b92555eb0a91b0160c5f7337fa52dc08ad14be5bacbab5928855b25ebc89d359389d786360c1d0d18ff2"

app = Flask(__name__)
app.secret_key = '3c6d3b49babfc5e2fdf06dc410e84f90'

# PC SETTING FOR DEVELOPMENT *** TODO COMMENT OUT
if PC_DEBUG:
    # CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.yaml")
    CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "config.yaml")
    LOCK_PATH = CONFIG_PATH + ".lock"
else:
# *** RPI SETTING *** TODO UNCOMMENT
    home_dir = os.path.expanduser("~")
    CONFIG_PATH = home_dir + "/config.yaml"
    LOCK_PATH = CONFIG_PATH + ".lock"

def check_auth(username, password):
    """Check if the provided username and password are correct"""
    return username == USERNAME and check_password_hash(PASSWORD_HASH, password)

def authenticate():
    """Send a 401 response to trigger basic auth"""
    response = Response(
        'Access denied.\n'
        'You must provide valid credentials.', 401,
        {'WWW-Authenticate': 'Basic realm="Login Required"'}
    )
    # Voeg headers toe om caching te voorkomen
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization

        if not auth or not check_auth(auth.username, auth.password):
            return authenticate()

        return f(*args, **kwargs)

    return decorated

@app.route('/')
@requires_auth
def index():
    config = retrieve_yaml_file()
    print(config)

    return render_template('index7.html', config=config)


# camera = cv2.VideoCapture(0, cv2.CAP_V4L2)

# camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
# camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 960)
# camera.set(cv2.CAP_PROP_FPS, 15)

camera = cv2.VideoCapture(0, cv2.CAP_V4L2)

fourcc = cv2.VideoWriter_fourcc(*'MJPG')
camera.set(cv2.CAP_PROP_FOURCC, fourcc)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
camera.set(cv2.CAP_PROP_FPS, 15)


if not camera.isOpened():
    print("ERROR: Could not open Microdia camera")
else:
    print("Microdia camera successfully opened")


def generate_frames():

    while True:

        success, frame = camera.read()

        if not success:
            print("ERROR: Could not read camera frame")
            break

        ret, buffer = cv2.imencode(
            '.jpg',
            frame,
            [int(cv2.IMWRITE_JPEG_QUALITY), 80]
        )

        if not ret:
            continue

        frame_bytes = buffer.tobytes()

        yield (
            b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' +
            frame_bytes +
            b'\r\n'
        )


# @app.route('/video_feed')
# def video_feed():

#     return Response(
#         generate_frames(),
#         mimetype='multipart/x-mixed-replace; boundary=frame'
#     )

@app.route('/video_feed')
@requires_auth
def video_feed():

    response = Response(
        generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    response.headers['Pragma'] = 'no-cache'

    return response

@app.route('/save_config', methods=['POST'])
@requires_auth
def save_config():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"status": "error", "message": "Invalid JSON object."}), 400

    tmp_path = CONFIG_PATH + ".tmp"

    try:
        with FileLock(LOCK_PATH, timeout=10):
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, "r", encoding="utf-8") as file:
                    current_config = yaml.safe_load(file) or {}
            else:
                current_config = {}

            deep_update(current_config, data)

            with open(tmp_path, "w", encoding="utf-8") as file:
                yaml.safe_dump(current_config, file, default_flow_style=False, sort_keys=False)
                file.flush()
                os.fsync(file.fileno())

            os.replace(tmp_path, CONFIG_PATH)

        return jsonify({"status": "success", "message": "Config saved."})

    except Exception as e:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        return jsonify({"status": "error", "message": str(e)}), 500
# def save_config():
#     data = request.json  # De nieuwe data van de POST request
#     print(data)

#     try:
#         # Lees de bestaande configuratie uit het YAML-bestand
#         try:
#             with FileLock(LOCK_PATH):
#                 with open(CONFIG_PATH, 'r') as file:
#                     current_config = yaml.safe_load(file) or {}
#         except FileNotFoundError:
#             current_config = {}

#         # Gebruik de deep_update-functie i.p.v. .update()
#         deep_update(current_config, data)

#         # Schrijf de gecombineerde configuratie terug naar het bestand
#         with FileLock(LOCK_PATH):
#             with open(CONFIG_PATH, 'w') as file:
#                 yaml.dump(current_config, file)

#         return jsonify({"status": "success", "message": "Config saved."})
    
#     except Exception as e:
#         return jsonify({"status": "error", "message": str(e)})



def deep_update(source, overrides):
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(source.get(key), dict):
            deep_update(source[key], value)
        else:
            source[key] = value

def save_config(config):
    tmp_path = CONFIG_PATH + ".tmp"
    backup_path = CONFIG_PATH + ".bak"
    with FileLock(LOCK_PATH):
        if os.path.exists(CONFIG_PATH):
            backup_tmp = backup_path + ".tmp"
            with open(CONFIG_PATH, 'rb') as source, open(backup_tmp, 'wb') as target:
                target.write(source.read())
                target.flush()
                os.fsync(target.fileno())
            os.replace(backup_tmp, backup_path)

        with open(tmp_path, 'w', encoding='utf-8') as file:
            yaml.safe_dump(config, file, default_flow_style=False, sort_keys=False)
            file.flush()
            os.fsync(file.fileno())

        os.replace(tmp_path, CONFIG_PATH)

@app.route('/get_config', methods=['GET'])
@requires_auth
def get_config():
    config = retrieve_yaml_file()
    return jsonify(config)

@app.route('/update_config', methods=['POST'])
@requires_auth
def update_config():
    data = request.json
    config = retrieve_yaml_file()

    save_config(config)
    return jsonify({'message': 'Config updated'}), 200

@app.route('/get_trigger_status', methods=['GET'])
@requires_auth
def get_trigger_status():
    config = retrieve_yaml_file()
    return jsonify({
        'system': config.get('activity', {}).get('system', 0),
        'voltage': config.get('activity', {}).get('voltage', 0),
        'load': config.get('activity', {}).get('load', 0)
        })

# Change the color of the header based on this GET request
@app.route('/get_countdown_vars', methods=['GET'])
@requires_auth
def get_countdown_vars():
    countdown_dict = get_local_socket_info()

    return jsonify({
        'rpi_yea': countdown_dict.get("rpi_year", 0),
        'rpi_mon': countdown_dict.get("rpi_month", 0),
        'rpi_day': countdown_dict.get("rpi_day", 0),
        'rpi_h': countdown_dict.get("rpi_hour", 0),
        'rpi_m': countdown_dict.get("rpi_minute", 0),
        'rpi_s': countdown_dict.get("rpi_second", 0),

        'sys_activity': countdown_dict.get("sys_activity", 0),
        'sys_ch': countdown_dict.get("sys_countdown_hour", 0),
        'sys_cm': countdown_dict.get("sys_countdown_minute", 0),
        'sys_cs': countdown_dict.get("sys_countdown_second", 0),

        'volt_activity': countdown_dict.get("volt_activity", 0),
        'volt_ch': countdown_dict.get("volt_countdown_hour", 0),
        'volt_cm': countdown_dict.get("volt_countdown_minute", 0),
        'volt_cs': countdown_dict.get("volt_countdown_second", 0),

        'load_activity': countdown_dict.get("load_activity", 0),
        'load_ch': countdown_dict.get("load_countdown_hour", 0),
        'load_cm': countdown_dict.get("load_countdown_minute", 0),
        'load_cs': countdown_dict.get("load_countdown_second", 0)
    })

# Run the webserver
if __name__ == '__main__':
    # app.run(host='0.0.0.0', port=5000, debug=True)
    app.run(
    host='0.0.0.0',
    port=5000,
    debug=False,
    use_reloader=False
)