# Foster.ai - ASL Text to Speech Translator

A Deep Learning-based American Sign Language (ASL) recognition system that converts sign language gestures into text and speech. The project features a CNN model for alphabet recognition and an LSTM model for dynamic sign language translation.

## Features

- **CNN Alphabet Recognition**: Recognize hand-spelled ASL alphabet characters (A-Z, space, delete, nothing)
- **LSTM Video Translation**: Translate dynamic sign language gestures into words (20 common ASL signs)
- **REST API Backend**: Flask-based API serving AI models
- **Streamlit Frontend**: Interactive web UI with webcam capture and file upload
- **Text-to-Speech**: Offline speech synthesis using pyttsx3
- **User Tracking**: SQLite database for user management and prediction statistics

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Streamlit Frontend                        │
│  (code/app/app.py) - Interactive UI with predictions       │
└───────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                    Flask REST API                            │
│  (code/api/api.py) - Serves CNN and LSTM models            │
└───────────────────────┬───────────────────────────────────┘
                          │
       ┌──────────────────┴──────────────────┐
       ▼                                     ▼
┌───────────────┐                    ┌───────────────┐
│    CNN Model  │                    │    LSTM Model  │
│ (ASL Alphabet)│                    │ (WLASL 20 words)│
└───────────────┘                    └───────────────┘
```

## Project Structure

```
asl_text_to_speech/
├── code/
│   ├── api/           # Flask REST API backend
│   │   └── api.py
│   ├── app/           # Streamlit frontend
│   │   ├── app.py
│   │   ├── auth.py
│   │   ├── ui.py
│   │   ├── video_logic.py
│   │   └── image_logic.py
│   ├── model/         # Deep learning models
│   │   ├── asl_alphabet_upgraded.h5  # CNN model
│   │   ├── wlasl20_lstm.h5           # LSTM model
│   │   ├── hand_landmarker.task      # MediaPipe model
│   │   ├── class_names.json          # CNN class names
│   │   └── wlasl20_class_names.json  # LSTM class names
│   └── config.py     # Portable configuration
├── dataset/          # Training data (not included)
├── diagrams/         # Architecture diagrams
├── start.bat         # Windows startup script
├── requirements.txt  # Python dependencies
└── README.md         # This file
```

## Requirements

- Python 3.8+
- OpenCV
- TensorFlow 2.10+
- MediaPipe
- Flask
- Streamlit

## Installation

### 1. Clone the repository
```bash
git clone https://github.com/manavdabhi/Foster.ai.git
cd Foster.ai
```

### 2. Create virtual environment (recommended)
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Download MediaPipe model (if not included)
Download `hand_landmarker.task` from MediaPipe's model zoo and place it in `code/model/`.

## Inference-Only Usage

This release includes pre-trained models for inference only. No training is required.

The project includes two models:
- **CNN Model** (`asl_alphabet_upgraded.h5`) - Hand-spelled ASL alphabet recognition (A-Z, space, delete, nothing)
- **LSTM Model** (`wlasl20_lstm.h5`) - Dynamic sign language translation (20 common ASL words)

Both models are included in the repository and ready to use.

## Running the Application

### Using the Windows batch script
```cmd
start.bat
```

### Or start services manually

**Terminal 1: Start Flask API**
```bash
python code/api/api.py
```

**Terminal 2: Start Streamlit UI**
```bash
streamlit run code/app/app.py
```

Then open `http://127.0.0.1:5000` in your browser.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/status` | GET | Check backend and model status |
| `/api/auth/signup` | POST | Create new user |
| `/api/auth/login` | POST | Authenticate user |
| `/api/predict/image` | POST | Upload images for prediction |
| `/api/predict/video` | POST | Upload video for prediction |
| `/api/users/stats/<username>` | GET | Get user statistics |

## Model Details

### CNN Model
- Architecture: Conv2D → MaxPool → Dense (softmax)
- Input: 96×96 RGB images
- Output: 29 classes (A-Z, space, del, nothing)
- Trained on ASL alphabet dataset

### LSTM Model
- Architecture: Bidirectional LSTM layers with Dropout
- Input: 30-frame sequence of 126-dim hand landmarks
- Output: 20 ASL words
- Trained on WLASL dataset

## Cross-Platform Compatibility

This project uses portable path handling - all paths are relative to the project root. The `code/config.py` file defines all paths using `os.path` for cross-platform compatibility.

## License

This is an educational project for academic purposes.

## References

- WLASL Dataset: https://github.com/datalogi/ASLLVD
- MediaPipe HandLandmarker: https://developers.google.com/mediapipe/solutions/vision/hand_landmarker