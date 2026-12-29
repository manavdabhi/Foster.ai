<div align="center">

<img src="installer/foster.png" width="96" alt="Foster.ai logo">

# Foster.ai

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
### From signs to words. From words to voice.

An ASL recognition app combining computer vision, deep learning and spoken output.

![Python](https://img.shields.io/badge/Python-3.10–3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![TensorFlow](https://img.shields.io/badge/TensorFlow-CNN%20%2B%20LSTM-FF6F00?style=flat-square&logo=tensorflow&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-REST%20API-111827?style=flat-square&logo=flask&logoColor=white)
![Windows](https://img.shields.io/badge/Desktop-Windows%20x64-2563EB?style=flat-square)

**[Download for Windows](https://github.com/manavdabhi/Foster.ai/releases/download/v2.2.1-windows/FosterAI-Setup.exe)** · **[Android app](ANDROID.md)** · **[Run from source](#run-from-source)** · **[Report an issue](https://github.com/manavdabhi/Foster.ai/issues)**

</div>

![Foster.ai dashboard showing model readiness, translation tools and prediction statistics](docs/images/dashboard.png)

---

Foster.ai recognizes ASL letters and isolated signs through your webcam, uploaded images and video clips. A Flask backend runs the models locally; the interface displays predictions and reads them aloud using the browser or WebView speech engine. Windows users can install it as a desktop app.

> **Scope:** an educational recognition system for a fixed vocabulary. It does not interpret unrestricted ASL conversations or translate full signed sentences.

## Webcam

Sign in to the Windows app or [run from source](#run-from-source) and sign in at http://127.0.0.1:5000. Open **Webcam → Start camera** and allow video access. Use a well-lit background and keep your hands in view. **Show hand lines** displays the tracked joints on the mirrored preview. The browser loads a local MediaPipe worker for the overlay and processes one fresh frame at a time. If the worker cannot start, the preview uses the server tracker.

- **Letters** suggests a static letter after two matching readings. J and Z require motion and are excluded.
- **Words** captures one sign when you select **Record sign**. Wait for **Sign now**, then sign for about 1.6 seconds. The model covers all 20 video words plus **eat, phone, please** and **where**. Expand **Supported words** for the full list.
- Check each suggestion before choosing **Add to text**. Edit the result and select **Speak**. Stop the camera to end capture. Leaving the page or hiding the tab also stops capture.

The browser sends JPEG frames to the same Flask server that serves the page. Use a local server to keep frames on your device. The app does not retain recordings or request audio. Browsers require localhost or HTTPS for camera access.

**Recognition limits.** The models can miss hands and misclassify unfamiliar gestures. See the [training and replay report](training/README.md).

## What you can do

| Feature | How it works |
| --- | --- |
| **Sign with your webcam** | Hold a letter steady or record one word, then review the suggestion and add it to your text. |
| **Spell with images** | Upload alphabet images; a CNN predicts A–Z and the `space`, `del` and `nothing` classes. |
| **Recognize a sign in a clip** | MediaPipe extracts hand landmarks; an LSTM predicts one of 20 supported words. |
| **Hear the result** | Speak recognized text through the interface's text-to-speech controls. Available voices depend on the device. |
| **Track usage** | Local SQLite accounts record image, video and total prediction counts. |
| **Choose your workspace** | Use the light/dark web dashboard or the Windows desktop window. |
| **Try the supplied samples** | Explore alphabet images and word clips in [Test Data](Test%20Data). |

## Windows release

**Version 2.2.1** lists Manav Dabhi as the Windows publisher. It includes live webcam recognition for 24 letters and 24 words, optional hand tracking lines and editable text with speech playback. Close Foster.ai before installing over an older version.

**[Download FosterAI-Setup.exe · Windows 10/11 x64 · 43.6 MiB](https://github.com/manavdabhi/Foster.ai/releases/download/v2.2.1-windows/FosterAI-Setup.exe)**
[Release notes and assets](https://github.com/manavdabhi/Foster.ai/releases/tag/v2.2.1-windows) · [All releases](https://github.com/manavdabhi/Foster.ai/releases)

1. Download and run `FosterAI-Setup.exe`.
2. Keep the internet connected. Setup includes Python 3.12 and downloads approximately **1 GB of AI dependencies**; allow around **3 GB of disk space**.
3. Open **Foster.ai** from the Start menu or desktop shortcut. Wait for the models to load, then create a local account or sign in.

The app installs per user and uses its own Python. Missing Microsoft Visual C++ or Edge WebView2 runtimes are installed when possible; runtime installation may request administrator approval. Closing the desktop window stops its server.

The installer is unsigned. Review its source and verify the download before deciding whether to run it.

<details>
<summary><strong>Verify the Windows installer</strong></summary>

In the download folder, run:

```powershell
Get-FileHash -Algorithm SHA256 .\FosterAI-Setup.exe
```

Expected SHA-256 for the published installer:

```text
e91c1cb29c62cafff8a3459bfeccd58f5b3ff3a41488792b2b275770f94fb2a1
```

</details>

### Android

A separate offline Android build is available in the **[Android release](https://github.com/manavdabhi/Foster.ai/releases/tag/v2.0-android)**. See [ANDROID.md](ANDROID.md) for its requirements and installation instructions. Android and Windows are distributed separately.

## Try your first prediction

1. Open the app and sign in.
2. Upload an image such as [A_test.jpg](Test%20Data/asl_alphabet_test/A_test.jpg) through the image workflow, or a short clip from [WLASL_test](Test%20Data/WLASL_test) through the video workflow.
3. Read the result, use the speech controls, and check your prediction statistics.

For video, keep both hands visible and use a short clip containing one supported sign. The API reports when no hands are detected and leaves the prediction blank when the top word confidence is not above 0.4.

## How the recognition works

```mermaid
flowchart LR
    I[Uploaded images] --> C[CNN · 96 × 96 RGB]
    V[Uploaded video] --> M[MediaPipe hand landmarks]
    M --> L[LSTM · 30 × 126 sequence]
    C --> A[Flask API]
    L --> A
    A --> U[Web dashboard / Windows WebView]
    U --> S[Text + speech]
    A --> D[(SQLite usage statistics)]
```

| Pipeline | Input | Output | Included assets |
| --- | --- | --- | --- |
| Alphabet CNN | 96 × 96 RGB images | 29 classes | `asl_alphabet_upgraded.h5`, `class_names.json` |
| Word LSTM | 30 frames × 126 hand-landmark values | 20 word classes | `wlasl20_lstm.h5`, `wlasl20_class_names.json` |
| Hand tracking | Video frames | Up to two hands, 21 landmarks each | `hand_landmarker.task` |

The video pipeline samples up to 30 frames across the clip, normalizes landmarks relative to each wrist and hand scale, and pads shorter sequences. Inference uses the included model files; **no training is needed to try the app**.

**Supported words:** all · before · black · book · candy · chair · clothes · computer · cousin · deaf · drink · fine · go · help · no · thin · walk · who · year · yes.

## Run from source

Use **Python 3.10–3.12** for this repository's documented environment. The installer uses pinned dependencies; the root `requirements.txt` uses minimum versions, so a source installation can resolve differently.

```powershell
git clone https://github.com/manavdabhi/Foster.ai.git
cd Foster.ai
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:FOSTER_HOST = "127.0.0.1"
python code/api/api.py
```

Open **http://127.0.0.1:5000**. Flask serves both the UI and the API.

On macOS/Linux, create and activate the environment with `python3 -m venv .venv` and `source .venv/bin/activate`, then use the same pip and launch commands, setting `FOSTER_HOST=127.0.0.1` in your shell. Dependency availability varies by platform; the packaged desktop installer targets Windows.

**Windows shortcut:** [start.bat](start.bat) creates an environment when needed, installs dependencies and opens the browser. It uses the API's default host unless `FOSTER_HOST` is set. For local use, set it to `127.0.0.1` before starting.

The models are already in `code/model/`. The web UI uses CDN assets, so this desktop/web build is not fully offline.

## API at a glance

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/` | Web interface |
| POST | `/api/webcam/track` | One JPEG for hand landmarks in word mode |
| POST | `/api/webcam/letters` | One JPEG in the multipart field `frame` |
| POST | `/api/webcam/words` | 6–16 ordered JPEGs in repeated `frame` fields |
| GET | `/api/status` | Model readiness and supported classes |
| POST | `/api/auth/signup` | Create a local account |
| POST | `/api/auth/login` | Check account credentials |
| POST | `/api/predict/image` | Multipart upload: `images`, optional `username` |
| POST | `/api/predict/video` | Multipart upload: `video`, optional `username` |
| GET | `/api/users/stats/<username>` | Prediction counts for a user |
| GET | `/api/users/count` | Registered account count |
| GET | `/api/users/all` | Usernames and prediction counts |

Example from PowerShell:

```powershell
curl.exe http://127.0.0.1:5000/api/status
curl.exe -X POST -F "images=@Test Data/asl_alphabet_test/A_test.jpg" http://127.0.0.1:5000/api/predict/image
```

This is a local educational app. The API's login check does not establish token-based authorization for the prediction or statistics endpoints; keep the service on localhost. The server defaults to `0.0.0.0` when `FOSTER_HOST` is unset.

## Repository guide

```text
Foster.ai/
├── code/
│   ├── api/api.py          # Flask routes and inference pipelines
│   ├── web/                # Single-page interface and logo
│   ├── model/              # Pretrained models, labels and model scripts
│   └── config.py           # Portable paths and app configuration
├── Test Data/              # Alphabet images and word-video samples
├── installer/              # Inno Setup, launcher and dependency setup
├── release/                # Windows installer matching the latest release
├── start.bat               # Windows source launcher
├── requirements.txt
└── ANDROID.md
```

SQLite data is created under `code/data/` at runtime; it is not required to clone and run the project.

## Build the Windows installer

With Inno Setup 6 installed:

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

The build script downloads the Python embeddable distribution and pip bootstrap, then produces `installer/Output/FosterAI-Setup.exe`.

| File | Responsibility |
| --- | --- |
| [FosterAI.iss](installer/FosterAI.iss) | Installation layout, shortcuts and uninstaller |
| [build.ps1](installer/build.ps1) | Download build inputs and compile the installer |
| [setup.ps1](installer/setup.ps1) | Install dependencies and check runtime imports |
| [launcher.py](installer/launcher.py) | Open the desktop window and start the API on an available local port |
| [requirements-installer.txt](installer/requirements-installer.txt) | Pinned desktop dependencies |

## Troubleshooting

| Problem | Check |
| --- | --- |
| Setup stops while downloading dependencies | Check connectivity and disk space, then rerun setup. Inspect `install.log` in the installation folder. |
| Desktop window never finishes loading | Inspect `logs/server.log`; verify Visual C++ and WebView2 runtimes. |
| A model is unavailable | Call `/api/status` and verify all model and label files exist under `code/model/`. |
| No word is returned for a video | Use one of the 20 supported words, keep hands in frame and improve lighting. |
| Speech is unavailable | Check device voices and the browser/WebView speech engine. |
| Port 5000 is occupied in a source run | Set `FOSTER_PORT` to an available port and open that port in the browser. |

## Recognition limits and dependencies

Recognition depends on framing, lighting, background and signing style. A model's confidence is not a measured accuracy guarantee. This README makes no benchmark claim for the bundled models.

The project uses TensorFlow/Keras, OpenCV, MediaPipe, Flask, SQLite, pywebview and the device's speech engine. Word recognition is based on a WLASL vocabulary; see the [WLASL project](https://github.com/dxli94/WLASL) for dataset information and usage terms.

## Contributors

| Contributor | Contribution |
| --- | --- |
| [Manav Dabhi](https://github.com/manavdabhi) | LSTM model development and API logic |
| [jaiminparekh08-spec](https://github.com/jaiminparekh08-spec) | Android application development |
| [zainshaikh4105-sketch](https://github.com/zainshaikh4105-sketch) | UI development |
| [vivekjignesh07-arch](https://github.com/vivekjignesh07-arch) | CNN model development |

## License

Except where otherwise noted, original project material is licensed under the **[Apache License 2.0](LICENSE)**. See [NOTICE](NOTICE) for contributor attribution. Third-party libraries, datasets, sample media, externally sourced models and map/transit data retain their respective licenses and terms; Apache 2.0 does not relicense those materials.
