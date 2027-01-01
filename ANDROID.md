# Foster.ai — Android App

**[⬇️ Download Foster.ai.apk (v2.2.0)](https://github.com/manavdabhi/Foster.ai/releases/download/v2.2.0-android/Foster.ai.apk)** (about 114.8 MiB, Android 9.0+ / API 28, `arm64-v8a`, `armeabi-v7a`, `x86_64`)

This Android app uses the exact same UI as the Windows/Web app, running all AI models and the local SQLite database directly on-device (LiteRT `CompiledModel` + MediaPipe Hand Landmarker `1.5.0`).

> Previous release for older phones (Android 7.0+): **[Foster.ai-offline.apk (v2.0)](https://github.com/manavdabhi/Foster.ai/releases/download/v2.0-android/Foster.ai-offline.apk)**

## Installation Steps
1. Open the downloaded `Foster.ai.apk` file on your phone.
2. If prompted, allow **Install from unknown sources** for your browser or file manager.
3. Tap **Install**, then open **Foster.ai** and sign up for a local account.

## Notes
- **Minimum Android version:** Android 9.0 (Pie / API 28)
- **On-device inference:** Alphabet CNN, Word LSTM, MediaPipe Hand Landmarker, webcam letter/word classifiers, and SQLite `users.db` all run locally on your phone.
- **Permissions & UI:** Grant **Camera** permission when using live webcam mode. Because `assets/web/index.html` is kept identical to the desktop web UI and loads Tailwind CSS and Google Fonts/Material Symbols from CDNs, internet access is needed for full styling on first load.

## Build from Source
Requires **JDK 17** and the **Android SDK** (platform `android-34`):

```powershell
cd Android
.\gradlew.bat assembleDebug
```

The built APK is written to `Android/app/build/outputs/apk/debug/app-debug.apk`.
