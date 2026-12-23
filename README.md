<p align="center"><img src="installer/foster.png" width="96" alt="Foster.ai logo"></p>

# Foster.ai - ASL Text to Speech Translator

## Download for Windows

**[⬇ Download FosterAI-Setup.exe](https://github.com/manavdabhi/Foster.ai/raw/main/release/FosterAI-Setup.exe)** (about 41 MB, Windows 10/11, 64-bit)

**[📱 Download for Android — Installation Guide](ANDROID.md)** (about 54 MB, Android 7.0+)

1. Run `FosterAI-Setup.exe`. It does not need administrator rights or a Python installation.
2. Setup brings its own Python 3.12 and downloads the AI libraries (about 1 GB, so keep the internet on). A window shows the progress; it takes about 5 minutes.
3. Open **Foster.ai** from the Start menu or the desktop shortcut. It opens as a desktop app in its own window, with a short loading screen while the AI models load. Closing the window stops it; no browser or console window is needed.

The installer does not use or change any Python already on the PC, and it fixes the common Windows problems that stop the app from starting: a Python version TensorFlow does not support, a `PATH` without `C:\Windows\System32` (the `msvcp140_1.dll` error), a missing Visual C++ runtime or Edge WebView2 runtime (both installed automatically if absent), and port 5000 already being in use. Uninstall it from **Settings > Apps** like any other program.

Windows SmartScreen may warn that the installer is from an unknown publisher, because it is not code-signed. Select **More info > Run anyway**.

---

A Deep Learning-based American Sign Language (ASL) recognition system that converts sign language gestures into text and speech. The project features a CNN model for alphabet recognition and an LSTM model for dynamic sign language translation.

## Features

- **CNN Alphabet Recognition**: Recognize hand-spelled ASL alphabet characters (A-Z, space, delete, nothing)
- **LSTM Video Translation**: Translate dynamic sign language gestures into words (20 common ASL signs)
- **REST API Backend**: Flask-based API serving AI models
- **Web UI**: Single-page dashboard (Northwind design system, Tailwind) served by Flask, with video and image upload, a users table and a light/dark theme
- **Text-to-Speech**: Spoken output through the browser's built-in speech engine
- **User Tracking**: SQLite database for user management and prediction statistics

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Web UI (browser)                          │
│  (code/web/index.html) - served by Flask at /              │
└───────────────────────┬───────────────────────────────────┘
                          │  fetch /api/...
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                    Flask REST API                            │
│  (code/api/api.py) - Serves the UI, CNN and LSTM models     │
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
│   ├── web/           # Web UI (single HTML file, no build step)
│   │   └── index.html
│   ├── data/          # SQLite user database (created on first run)
│   ├── model/         # Deep learning models
│   │   ├── asl_alphabet_upgraded.h5  # CNN model
│   │   ├── wlasl20_lstm.h5           # LSTM model
│   │   ├── hand_landmarker.task      # MediaPipe model
│   │   ├── class_names.json          # CNN class names
│   │   └── wlasl20_class_names.json  # LSTM class names
│   └── config.py     # Portable configuration
├── dataset/          # Training data (not included)
├── diagrams/         # Architecture diagrams
├── installer/        # Windows installer source (Inno Setup + setup script)
├── release/          # Built FosterAI-Setup.exe
├── start.bat         # Windows startup script for developers
├── requirements.txt  # Python dependencies
└── README.md         # This file
```

## Requirements

Only needed when running from source (the Windows installer takes care of these):

- Python 3.10, 3.11 or 3.12 (TensorFlow has no build for newer Python versions)
- The packages in `requirements.txt` (TensorFlow, MediaPipe, OpenCV, Flask, bcrypt)
- On Windows, the Microsoft Visual C++ Redistributable (x64)
- A modern browser (the UI loads Tailwind and fonts from a CDN, so it needs internet access)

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

### Windows installer
See [Download for Windows](#download-for-windows) above.

### From source, one click (Windows)
Double-click `start.bat`. The first time, it finds Python 3.10-3.12 through the `py` launcher, creates a `venv` folder and installs `requirements.txt`. It starts the server (using `venv` or `.venv` if one exists in the project folder), waits until the AI models have loaded, then opens Foster.ai in your browser. If the server is already running, it just opens the browser.

### Or start it manually
```bash
python code/api/api.py
```

Then open `http://127.0.0.1:5000` in your browser. One process serves both the API and the UI.

If you used the old Streamlit version, the user database at `code/app/users.db` is moved to `code/data/users.db` the first time the API starts.

## Building the installer

1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Run:
   ```powershell
   powershell -ExecutionPolicy Bypass -File installer\build.ps1
   ```
   It downloads the official Python 3.12 embeddable package (checksum-verified) and `get-pip.py` into `installer/cache/`, then writes `installer/Output/FosterAI-Setup.exe`. Copy that to `release/` to publish it.

How it fits together:

| File | Role |
|------|------|
| `installer/FosterAI.iss` | Inno Setup script: per-user install, shortcuts, uninstaller |
| `installer/setup.ps1` | Runs after the files are copied: unpacks Python, installs pip and the pinned packages, installs the Visual C++ and WebView2 runtimes if missing, checks everything imports. Running the installer again repairs a broken install. |
| `installer/requirements-installer.txt` | Exact package versions the installer uses (`requirements-build.txt` is installed first) |
| `installer/launcher.py` | The desktop app the shortcuts run (with `pythonw.exe`): opens a Foster.ai window (pywebview on Edge WebView2) with a loading screen, fixes `PATH`, starts the server on a free local port (5000-5020) and shows the app when the models are ready. Closing the window stops the server; only one copy runs at a time. Server output goes to `logs/server.log` in the install folder. |
| `installer/make_icon.py` | Regenerates the logo: `foster.ico` and `code/web/logo.png` |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Web UI |
| `/api/status` | GET | Backend and model status, plus class lists |
| `/api/auth/signup` | POST | Create new user |
| `/api/auth/login` | POST | Authenticate user |
| `/api/predict/image` | POST | Upload images for prediction |
| `/api/predict/video` | POST | Upload video for prediction |
| `/api/users/stats/<username>` | GET | Get user statistics |
| `/api/users/count` | GET | Number of registered users |
| `/api/users/all` | GET | All users with prediction counts |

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
