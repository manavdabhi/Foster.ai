"""Portable configuration for ASL Text to Speech project.
All paths are relative to this file's location for cross-device compatibility."""

import os

# Base directory of the project (where this config.py is located)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

# SQLite user database (moved out of the old Streamlit folder on first start)
DB_PATH = os.path.join(BASE_DIR, 'data', 'users.db')
LEGACY_DB_PATH = os.path.join(BASE_DIR, 'app', 'users.db')

# Web UI served by Flask at http://127.0.0.1:5000
WEB_DIR = os.path.join(BASE_DIR, 'web')

# CNN model for alphabetical sign recognition
CNN_MODEL_PATH = os.path.join(BASE_DIR, 'model', 'asl_alphabet_upgraded.h5')
CNN_CLASSES_PATH = os.path.join(BASE_DIR, 'model', 'class_names.json')

# LSTM model for word-level sign translation (WLASL 20-word vocabulary)
WLASL20_MODEL_PATH = os.path.join(BASE_DIR, 'model', 'wlasl20_lstm.h5')
WLASL20_CLASSES_PATH = os.path.join(BASE_DIR, 'model', 'wlasl20_class_names.json')

# MediaPipe Hand Landmarker model for keypoint extraction
MP_MODEL_PATH = os.path.join(BASE_DIR, 'model', 'hand_landmarker.task')
