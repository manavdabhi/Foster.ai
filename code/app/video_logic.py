import requests

API_VIDEO_PREDICT_URL = "http://127.0.0.1:5000/api/predict/video"
API_STATUS_URL = "http://127.0.0.1:5000/api/status"


def get_backend_status():
    try:
        response = requests.get(API_STATUS_URL, timeout=3)
        return response.json()
    except Exception:
        return None


def process_video_via_api(video_bytes, filename="uploaded_video.mp4", username=None):
    try:
        files = {'video': (filename, video_bytes, 'video/mp4')}
        form_data = {}
        if username:
            form_data['username'] = username

        response = requests.post(API_VIDEO_PREDICT_URL, files=files, data=form_data, timeout=120)
        data = response.json()

        if data.get("success"):
            return True, data.get("dominant_sign", ""), data.get("confidence", 0)
        else:
            return False, data.get("message", "Prediction failed on server"), 0

    except requests.exceptions.ConnectionError:
        return False, "⚠️ Error: Flask REST Server is not running on http://127.0.0.1:5000. Please start `python code/api/api.py`.", 0
    except requests.exceptions.Timeout:
        return False, "⚠️ Error: Request timed out. Server is taking too long to process.", 0
    except Exception as e:
        return False, f"Connection error: {e}", 0
