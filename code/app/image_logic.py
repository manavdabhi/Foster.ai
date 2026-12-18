import cv2
import numpy as np
import requests

API_IMAGE_PREDICT_URL = "http://127.0.0.1:5000/api/predict/image"


def generate_thumbnails(uploaded_files):
    """Generate in-memory thumbnails for UI preview."""
    thumbnails = []
    for uploaded_file in uploaded_files:
        uploaded_file.seek(0)
        file_bytes = uploaded_file.read()
        np_bytes = np.asarray(bytearray(file_bytes), dtype=np.uint8)
        img = cv2.imdecode(np_bytes, cv2.IMREAD_COLOR)
        if img is not None:
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            thumbnails.append({"name": uploaded_file.name, "image": img_rgb})
    return thumbnails


def process_image_batch_via_api(uploaded_files, username=None):
    thumbnails = []
    files_payload = []

    for uploaded_file in uploaded_files:
        uploaded_file.seek(0)
        file_bytes = uploaded_file.read()
        
        # Generate thumbnail for UI preview
        np_bytes = np.asarray(bytearray(file_bytes), dtype=np.uint8)
        img = cv2.imdecode(np_bytes, cv2.IMREAD_COLOR)
        if img is not None:
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            thumbnails.append({"name": uploaded_file.name, "image": img_rgb})

        # Add to multipart payload for Flask
        files_payload.append(('images', (uploaded_file.name, file_bytes, uploaded_file.type)))

    if not files_payload:
        return [], False, "No images selected."

    form_data = {}
    if username:
        form_data['username'] = username

    try:
        response = requests.post(API_IMAGE_PREDICT_URL, files=files_payload, data=form_data, timeout=60)
        data = response.json()
        if data.get("success"):
            return thumbnails, True, data.get("prediction", "")
        else:
            return thumbnails, False, f"Server Error: {data.get('message', 'Prediction failed')}"
    except requests.exceptions.ConnectionError:
        return thumbnails, False, "⚠️ Flask REST Server is not running on http://127.0.0.1:5000. Please start `python code/api/api.py`."
    except requests.exceptions.Timeout:
        return thumbnails, False, "⚠️ Request timed out. The server is still processing or under heavy load."
    except Exception as e:
        return thumbnails, False, f"Connection error: {e}"
