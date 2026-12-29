import json
import os
import shutil
import sqlite3
import tempfile
import sys

# TensorFlow looks up the Visual C++ runtime (msvcp140_1.dll) through PATH.
# If Windows' own folders have dropped out of PATH, it fails even though the
# runtime is installed, so put them back for this process before importing it.
if os.name == 'nt':
    _win = os.environ.get('SystemRoot', r'C:\Windows')
    _path = os.environ.get('PATH', '')
    _have = {p.rstrip('\\').lower() for p in _path.split(';') if p}
    _missing = [d for d in (os.path.join(_win, 'System32'), _win) if d.lower() not in _have]
    if _missing:
        os.environ['PATH'] = ';'.join(_missing + [_path])

from PIL import Image
import bcrypt
import cv2
import numpy as np
from flask import Flask, jsonify, request, send_from_directory
import tensorflow as tf
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from webcam import classify, load_model
from config import DB_PATH, LEGACY_DB_PATH, WEB_DIR, CNN_MODEL_PATH, CNN_CLASSES_PATH, WLASL20_MODEL_PATH, WLASL20_CLASSES_PATH, MP_MODEL_PATH

app = Flask(__name__, static_folder=None)


# ==========================================
# Web UI (static single-page app in code/web)
# ==========================================
@app.route('/')
def index():
    return send_from_directory(WEB_DIR, 'index.html')


@app.route('/logo.png')
def logo():
    return send_from_directory(WEB_DIR, 'logo.png')


# ==========================================
# Database Helpers
# ==========================================
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    # One-time move of the database from the old Streamlit folder (code/app/users.db)
    if not os.path.exists(DB_PATH) and os.path.exists(LEGACY_DB_PATH):
        shutil.move(LEGACY_DB_PATH, DB_PATH)
        print(f"[+] [Flask] Moved user database to {DB_PATH}")
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            image_predictions INTEGER DEFAULT 0,
            video_predictions INTEGER DEFAULT 0,
            total_predictions INTEGER DEFAULT 0
        )
    ''')

    for col in ['image_predictions', 'video_predictions', 'total_predictions']:
        try:
            conn.execute(f'ALTER TABLE users ADD COLUMN {col} INTEGER DEFAULT 0')
        except sqlite3.OperationalError:
            pass
    conn.commit()
    conn.close()

def increment_user_stats(username, stat_type="image"):
    
    if not username:
        return
    try:
        conn = get_db_connection()
        if stat_type == "image":
            conn.execute('UPDATE users SET image_predictions = COALESCE(image_predictions, 0) + 1, total_predictions = COALESCE(total_predictions, 0) + 1 WHERE username = ?', (username,))
        elif stat_type == "video":
            conn.execute('UPDATE users SET video_predictions = COALESCE(video_predictions, 0) + 1, total_predictions = COALESCE(total_predictions, 0) + 1 WHERE username = ?', (username,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[-] [Flask] Error updating user stats: {e}")

init_db()

# ==========================================
# Load AI Models on Server Startup
# ==========================================
print("[Flask] Initializing AI Models...")

# 1. Load CNN Alphabet Model
cnn_model = None
cnn_actions = []
try:
    cnn_model = tf.keras.models.load_model(CNN_MODEL_PATH, compile=False)
    with open(CNN_CLASSES_PATH, 'r') as f:
        cnn_actions = json.load(f)
    print(f"[+] [Flask] CNN Model loaded successfully ({len(cnn_actions)} classes).")
except Exception as e:
    print(f"[-] [Flask] Error loading CNN model: {e}")

# 2. Load LSTM Video Model (WLASL 20-word model)
lstm_model = None
lstm_actions = []

@tf.keras.utils.register_keras_serializable(package="Custom")
class CompatibleLSTM(tf.keras.layers.LSTM):
    def __init__(self, *args, **kwargs):
        kwargs.pop('time_major', None)
        super().__init__(*args, **kwargs)

custom_objs = {
    'LSTM': CompatibleLSTM,
    'Bidirectional': tf.keras.layers.Bidirectional,
    'Masking': tf.keras.layers.Masking,
    'Dense': tf.keras.layers.Dense,
    'Dropout': tf.keras.layers.Dropout
}
try:
    lstm_model = tf.keras.models.load_model(WLASL20_MODEL_PATH, custom_objects=custom_objs, compile=False)
    with open(WLASL20_CLASSES_PATH, 'r') as f:
        lstm_actions = json.load(f)
    print(f"[+] [Flask] WLASL 20-word LSTM Model loaded ({len(lstm_actions)} classes).")
except Exception as e:
    print(f"[-] [Flask] Error loading LSTM model: {e}")

# 3. Initialize MediaPipe Hand Landmarker
hand_landmarker = None
try:
    base_options = mp_python.BaseOptions(model_asset_path=MP_MODEL_PATH)
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        num_hands=2,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5
    )
    hand_landmarker = vision.HandLandmarker.create_from_options(options)
    print("[+] [Flask] MediaPipe Hand Landmarker initialized.")
except Exception as e:
    print(f"[-] [Flask] Error initializing MediaPipe: {e}")

# Pre-warm AI Models
try:
    if cnn_model is not None:
        cnn_model(np.zeros((1, 96, 96, 3), dtype=np.float32), training=False)
        print("[+] [Flask] CNN Model warmed up.")
    if lstm_model is not None:
        lstm_model(np.zeros((1, 30, 126), dtype=np.float32), training=False)
        print("[+] [Flask] LSTM Model warmed up.")
except Exception as e:
    print(f"[-] [Flask] Model warm-up note: {e}")


def normalize_landmarks(keypoints):
    normalized = keypoints.copy()
    for hand_start in [0, 63]:
        hand = normalized[hand_start:hand_start + 63]
        if np.count_nonzero(hand) == 0:
            continue
        hand_reshaped = hand.reshape(21, 3)
        wrist = hand_reshaped[0].copy()
        hand_reshaped -= wrist
        scale = np.linalg.norm(hand_reshaped[9])
        if scale > 1e-6:
            hand_reshaped /= scale
        normalized[hand_start:hand_start + 63] = hand_reshaped.flatten()
    return normalized


# ==========================================
# REST API Endpoints
# ==========================================

@app.get('/tracker/<path:asset>')
def tracker_asset(asset):
    return send_from_directory(os.path.join(WEB_DIR, 'tracker'), asset)


@app.get('/webcam-hand.task')
def webcam_hand_model():
    return send_from_directory(os.path.dirname(MP_MODEL_PATH), os.path.basename(MP_MODEL_PATH))


@app.route('/webcam.js')
def webcam_script():
    return send_from_directory(WEB_DIR, 'webcam.js')


try:
    webcam_models = {name: load_model(name) for name in ('letters', 'words')}
except (OSError, ValueError) as exc:
    webcam_models = {}
    print(f"Webcam models unavailable: {exc}")


@app.post('/api/webcam/<mode>')
def webcam(mode):
    if mode not in ('letters', 'words', 'track'):
        return jsonify(message='Unknown webcam mode'), 404
    if not webcam_models or hand_landmarker is None:
        return jsonify(message='Webcam models unavailable. Check the server log.'), 503
    if not request.content_length or request.content_length > 4_000_000:
        return jsonify(message='Invalid camera upload size'), 413
    frames = request.files.getlist('frame')
    valid_count = len(frames) == 1 if mode != 'words' else 6 <= len(frames) <= 16
    if not valid_count:
        return jsonify(message='Invalid frame count'), 400
    hands = []
    for frame in frames:
        try:
            with Image.open(frame.stream, formats=['JPEG']) as image:
                if image.width > 960 or image.height > 960:
                    return jsonify(message='Camera frame too large'), 413
                rgb = np.asarray(image.convert('RGB'))
        except (OSError, ValueError, Image.DecompressionBombError):
            return jsonify(message='Invalid camera frame'), 400
        # A border gives the detector room to crop close-up fingers.
        original = []
        attempts = [rgb]
        if mode == 'letters':
            border = round(min(rgb.shape[:2]) * .3)
            attempts.append(cv2.copyMakeBorder(rgb, border, border, border, border,
                                               cv2.BORDER_CONSTANT))
        for pixels in attempts:
            result = hand_landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=pixels))
            points = np.zeros((2, 21, 3))
            lines = []
            for index, landmarks in enumerate(result.hand_landmarks):
                side = result.handedness[index][0].index
                if points[side].any():
                    side = 1 - side
                points[side] = [[p.x, p.y, p.z] for p in landmarks]
                offset = 0 if pixels is rgb else border
                xy = points[side, :, :2] * pixels.shape[1::-1]
                lines.append(((xy - offset) / rgb.shape[1::-1]).tolist())
            if mode == 'track':
                return jsonify(landmarks=lines)
            if mode == 'words':
                if lines:
                    hands.append(points)
                break
            if len(lines) > 1:
                return jsonify(label=None, landmarks=lines, message='Use one hand for letters.')
            if lines:
                guess = classify(webcam_models[mode], points[side][None], mode)
                if guess['label']:
                    return jsonify(**guess, landmarks=lines)
                if pixels is rgb:
                    original = lines
        if mode == 'letters':
            return jsonify(label=None, landmarks=lines or original,
                           message='Hold one hand steady with every finger in view.')
    if len(hands) < max(6, len(frames) // 2):
        return jsonify(label=None, message='Keep your hands in view and try again.')
    return jsonify(classify(webcam_models[mode], np.asarray(hands), mode))


@app.route('/api/status', methods=['GET'])
def get_status():
    return jsonify({
        "status": "online",
        "version": "2.2.0",
        "cnn_model_loaded": cnn_model is not None,
        "lstm_model_loaded": lstm_model is not None,
        "mediapipe_loaded": hand_landmarker is not None,
        "webcam_ready": bool(webcam_models) and hand_landmarker is not None,
        "webcam_classes": {k: m["labels"].tolist() for k, m in webcam_models.items()},
        "cnn_classes": cnn_actions,
        "lstm_classes": lstm_actions
    })


@app.route('/api/users/count', methods=['GET'])
def get_user_count():
    try:
        conn = get_db_connection()
        count = conn.execute("SELECT COUNT(*) as count FROM users").fetchone()
        conn.close()
        return jsonify({"success": True, "user_count": count['count']})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/users/stats/<username>', methods=['GET'])
def get_user_stats(username):
    """Get activity statistics for a specific user from SQLite."""
    try:
        conn = get_db_connection()
        user = conn.execute('SELECT image_predictions, video_predictions, total_predictions FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        if user:
            return jsonify({
                "success": True,
                "image_predictions": user['image_predictions'] or 0,
                "video_predictions": user['video_predictions'] or 0,
                "total_predictions": user['total_predictions'] or 0
            })
        return jsonify({"success": False, "message": "User not found"}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/users/all', methods=['GET'])
def get_all_users_stats():
    """Get all users and their prediction counts from SQLite."""
    try:
        conn = get_db_connection()
        rows = conn.execute('''
            SELECT id, username,
                   COALESCE(image_predictions, 0) AS image_predictions,
                   COALESCE(video_predictions, 0) AS video_predictions,
                   COALESCE(total_predictions, 0) AS total_predictions
            FROM users
            ORDER BY total_predictions DESC, id ASC
        ''').fetchall()
        conn.close()
        return jsonify({"success": True, "users": [dict(r) for r in rows]})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/auth/signup', methods=['POST'])
def signup():
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        return jsonify({"success": False, "message": "Username and password are required."}), 400

    conn = get_db_connection()
    try:
        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        conn.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, password_hash))
        conn.commit()
        return jsonify({"success": True, "message": "User registered successfully."})
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "message": "Username already exists."}), 409
    except Exception as e:
        return jsonify({"success": False, "message": f"Database error: {e}"}), 500
    finally:
        conn.close()


@app.route('/api/auth/login', methods=['POST'])
def login():
    """Authenticate a user against users.db."""
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        return jsonify({"success": False, "message": "Username and password are required."}), 400

    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()

    if user and bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
        return jsonify({"success": True, "message": "Login successful.", "username": username})
    elif user:
        return jsonify({"success": False, "message": "Incorrect password."}), 401
    else:
        return jsonify({"success": False, "message": "Username not found."}), 404


@app.route('/api/predict/image', methods=['POST'])
def predict_image():
    if cnn_model is None:
        return jsonify({"success": False, "message": "CNN model not loaded on server."}), 500

    files = request.files.getlist('images')
    if not files:
        return jsonify({"success": False, "message": "No images provided."}), 400

    username = request.form.get('username', '').strip()

    processed_images = []

    for uploaded_file in files:
        file_bytes = np.asarray(bytearray(uploaded_file.read()), dtype=np.uint8)
        img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        if img is None:
            continue

        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img_resized = cv2.resize(img_rgb, (96, 96))
        processed_images.append(img_resized)

    if not processed_images:
        return jsonify({"success": False, "message": "Could not decode any valid images."}), 400

    # Single vectorized forward pass for the entire batch
    batch_tensor = np.array(processed_images, dtype=np.float32)
    preds = cnn_model(batch_tensor, training=False).numpy()

    batch_predictions = []
    for pred in preds:
        pred_idx = int(np.argmax(pred))
        char_pred = cnn_actions[pred_idx] if cnn_actions and pred_idx < len(cnn_actions) else str(pred_idx)

        if char_pred.lower() == 'space':
            batch_predictions.append(" ")
        elif char_pred.lower() == 'del':
            if batch_predictions:
                batch_predictions.pop()
        elif char_pred.lower() != 'nothing':
            batch_predictions.append(char_pred)

    final_word = "".join(batch_predictions)

    if username:
        increment_user_stats(username, "image")

    return jsonify({
        "success": True,
        "prediction": final_word,
        "count": len(files)
    })


@app.route('/api/predict/video', methods=['POST'])
def predict_video():
    if lstm_model is None or hand_landmarker is None:
        return jsonify({"success": False, "message": "LSTM Model or MediaPipe Landmarker not loaded."}), 500

    if 'video' not in request.files:
        return jsonify({"success": False, "message": "No video file provided."}), 400

    username = request.form.get('username', '').strip()
    video_file = request.files['video']

    # Save to temp file for OpenCV video capture
    tfile = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
    video_file.save(tfile.name)
    tfile_path = tfile.name
    tfile.close()

    try:
        vf = cv2.VideoCapture(tfile_path)
        total_frames = int(vf.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 0:
            total_frames = 30

        if total_frames <= 30:
            target_indices = set(range(total_frames))
        else:
            target_indices = set(np.linspace(0, total_frames - 1, 30, dtype=int))

        sequence = []
        frame_idx = 0
        frames_with_hands = 0

        while vf.isOpened():
            ret, frame = vf.read()
            if not ret:
                break

            if frame_idx in target_indices:
                img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
                results = hand_landmarker.detect(mp_image)

                lh = np.zeros(21 * 3)
                rh = np.zeros(21 * 3)

                if results.hand_landmarks:
                    frames_with_hands += 1
                    for idx, hand_handedness in enumerate(results.handedness):
                        hand_type = hand_handedness[0].category_name
                        landmarks = results.hand_landmarks[idx]
                        coords = np.array([[lm.x, lm.y, lm.z] for lm in landmarks]).flatten()

                        if hand_type == 'Right':
                            lh = coords
                        elif hand_type == 'Left':
                            rh = coords

                keypoints = np.concatenate([lh, rh])
                keypoints = normalize_landmarks(keypoints)

                sequence.append(keypoints)

            frame_idx += 1

        vf.release()

        # With no hands in any frame the input is all zeros, which the LSTM
        # confidently (and wrongly) reads as a word. Report "no sign" instead.
        if frames_with_hands == 0:
            if username:
                increment_user_stats(username, "video")
            return jsonify({
                "success": True,
                "dominant_sign": "",
                "confidence": 0.0,
                "frames_processed": len(sequence),
                "frames_with_hands": 0,
                "message": "No hands were detected in this video."
            })

        if len(sequence) < 30:
            while len(sequence) < 30:
                sequence.append(np.zeros(126))
        else:
            sequence = sequence[:30]

        input_data = tf.constant(np.expand_dims(sequence, axis=0), dtype=tf.float32)
        res = lstm_model(input_data, training=False)[0].numpy()
        pred_idx = int(np.argmax(res))
        confidence = float(res[pred_idx])

        dominant_sign = ""
        if confidence > 0.4 and lstm_actions and pred_idx < len(lstm_actions):
            dominant_sign = lstm_actions[pred_idx]

        if username:
            increment_user_stats(username, "video")

        return jsonify({
            "success": True,
            "dominant_sign": dominant_sign,
            "confidence": round(confidence, 4),
            "frames_processed": len(sequence),
            "frames_with_hands": frames_with_hands
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

    finally:
        try:
            os.remove(tfile_path)
        except OSError:
            pass


if __name__ == '__main__':
    # FOSTER_HOST / FOSTER_PORT let the Windows launcher pick a free local port.
    host = os.environ.get('FOSTER_HOST', '0.0.0.0')
    port = int(os.environ.get('FOSTER_PORT', '5000'))
    print(f"[*] [Flask] Foster.ai starting: open http://127.0.0.1:{port} in your browser")
    app.run(host=host, port=port, debug=False)