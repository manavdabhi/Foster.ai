"""Run against a local Foster server. Never opens a camera."""
from pathlib import Path
import sys
import cv2
import numpy as np
import requests

ROOT = Path(__file__).resolve().parents[1] / 'Test Data'
URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:5000'


def send(mode, frames):
    files = [('frame', ('camera.jpg', cv2.imencode('.jpg', frame,
              [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes())) for frame in frames]
    return requests.post(f'{URL}/api/webcam/{mode}', files=files, timeout=30)


def clip(label):
    cap = cv2.VideoCapture(str(ROOT / 'WLASL_test' / (label + '.mp4')))
    frames = []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        h, w = img.shape[:2]
        frames.append(cv2.resize(img, (640, round(640 * h / w))))
    cap.release()
    return [frames[i] for i in np.linspace(0, len(frames) - 1, 14, dtype=int)]


if __name__ == '__main__':
    blank = np.zeros((480, 640, 3), np.uint8)
    assert send('words', [blank]).status_code == 400
    assert send('letters', [blank]).json()['label'] is None
    assert requests.post(URL + '/api/webcam/letters', files={'frame': b'bad'}, timeout=5).status_code == 400
    results = {}
    for letter in 'ABCDEFGHIKLMNOPQRSTUVWXY':
        frame = cv2.imread(str(ROOT / 'asl_alphabet_test' / (letter + '_test.jpg')))
        results[letter] = send('letters', [frame]).json()['label']
    classes = requests.get(URL + '/api/status', timeout=5).json()
    assert set(classes['lstm_classes']) <= set(classes['webcam_classes']['words'])
    sample = cv2.imread(str(ROOT / 'asl_alphabet_test/L_test.jpg'))
    assert len(send('track', [sample]).json()['landmarks'][0]) == 21
    for word in classes['lstm_classes']:
        results[word] = send('words', clip(word)).json()['label']
    print(results)
    assert results['L'] == 'L' and results['yes'] == 'yes'
