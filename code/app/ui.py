from collections import Counter
import pyttsx3
import requests
import streamlit as st
from video_logic import process_video_via_api, get_backend_status
from image_logic import process_image_batch_via_api, generate_thumbnails
from auth import get_user_stats


def speak_text(text):
    """Speak text using pyttsx3 offline text-to-speech engine."""
    if not text or not text.strip():
        return
    try:
        engine = pyttsx3.init()
        engine.setProperty('rate', 150)
        engine.setProperty('volume', 1.0)
        engine.say(text.strip())
        engine.runAndWait()
        engine.stop()
    except Exception as e:
        st.error(f"Text-to-Speech Error: {e}")


def render_dashboard():
    st.title("🏠 Foster.ai")
    st.caption("ASL SIGN LANGUAGE TO TEXT AND SPEECH TRANSLATOR")
    st.success(f"Welcome back, {st.session_state.current_user}!")

    # Check Flask REST API status
    backend_info = get_backend_status()
    is_online = backend_info is not None and backend_info.get("status") == "online"

    if is_online: 
        st.info(f"🟢 **REST API Backend**: Online (Port 5000) | Active Models: CNN & LSTM ({backend_info.get('lstm_model_type', 'WLASL20')})")
    else:
        st.warning("⚠️ **REST API Backend**: Offline. Please run `python code/api/api.py` to enable AI predictions.")

    # Fetch persistent user statistics from SQLite database
    user_stats = get_user_stats(st.session_state.current_user)

    st.subheader("📊 System & AI Model Statistics")
    m_col1, m_col2, m_col3 = st.columns(3)
    with m_col1:
        st.metric(label="🔤 CNN Alphabet Model", value="29 Classes", help="A-Z, space, del, nothing")
    with m_col2:
        st.metric(label="🎥 LSTM Dynamic Model", value="20 Action Words", help="WLASL 20-word temporal gesture model")
    with m_col3:
        st.metric(label="⚙️ System Architecture", value="Flask REST + SQLite", help="Decoupled microservice architecture")

    st.subheader(f"👤 Activity Statistics for {st.session_state.current_user}")
    u_col1, u_col2, u_col3 = st.columns(3)
    with u_col1:
        st.metric(label="🖼️ Images Analyzed", value=user_stats.get("image_predictions", 0))
    with u_col2:
        st.metric(label="🎬 Videos Translated", value=user_stats.get("video_predictions", 0))
    with u_col3:
        st.metric(label="📈 Total Predictions", value=user_stats.get("total_predictions", 0))

    st.divider()
    st.subheader("🚀 Features & Prediction Modules")

    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.subheader("✋ Dynamic Video Translation")
            st.write("Translate dynamic sign language gestures and words from video files using MediaPipe hand landmark extraction and Bidirectional LSTM.")
            if st.button("Open Video Translator", key="nav_capture", type="primary", use_container_width=True):
                st.session_state.page = "capture"
                st.rerun()

    with col2:
        with st.container(border=True):
            st.subheader("🖼️ Static Alphabet Prediction")
            st.write("Predict finger-spelled ASL alphabet characters from single or batch image uploads using a Deep Convolutional Neural Network (CNN).")
            if st.button("Open Image Predictor", key="nav_image", type="primary", use_container_width=True):
                st.session_state.page = "image"
                st.rerun()


def render_admin():
    st.title("🛡️ Admin Panel")
    st.caption("All users activity and prediction history")
    if st.button("⬅️ Back to Dashboard"):
        st.session_state.page = "dashboard"
        st.rerun()

    try:
        resp = requests.get("http://127.0.0.1:5000/api/users/all", timeout=3)
        users_data = resp.json().get("users", []) if resp.ok else []
    except Exception:
        users_data = []

    if users_data:
        st.dataframe(users_data, use_container_width=True, hide_index=True)
        st.bar_chart(
            {u["username"]: {"Images": u["image_predictions"], "Videos": u["video_predictions"]} for u in users_data}
        )
    else:
        st.info("No user records available.")


def render_capture():
    if not st.session_state.logged_in:
        st.warning("⚠ Please login first.")
        st.stop()

    st.title("✋ Video Sign Language Translation (LSTM)")
    st.write("Upload a video of a hand sign sequence and click **Analyze Video** to translate.")

    if 'captured_text' not in st.session_state:
        st.session_state.captured_text = ""

    uploaded_video = st.file_uploader("Choose a video file...", type=["mp4", "mov", "avi"])

    if uploaded_video is not None:
        col_vid1, col_vid2, col_vid3 = st.columns([1, 1.6, 1])
        with col_vid2:
            st.video(uploaded_video)
            
            if st.button("🚀 Analyze Video", type="primary", use_container_width=True):
                with st.spinner("Analyzing video frames via LSTM Model..."):
                    video_bytes = uploaded_video.read()
                    success, dominant_sign, conf = process_video_via_api(
                        video_bytes, 
                        filename=uploaded_video.name, 
                        username=st.session_state.current_user
                    )

                    if success:
                        if dominant_sign:
                            st.session_state.captured_text = (st.session_state.captured_text + " " + dominant_sign).strip()
                            confidence_pct = conf * 100 if conf <= 1.0 else conf
                            st.success(f"Prediction Complete! Detected Sign: **{dominant_sign}** (Confidence: {confidence_pct:.1f}%)")
                            st.bar_chart({dominant_sign: confidence_pct, "Other": max(0.0, 100.0 - confidence_pct)})
                        else:
                            st.warning("Video processed, but no confident sign was detected.")
                    else:
                        st.error(dominant_sign)

    st.divider()
    st.subheader("Predicted Word")

    with st.container(border=True):
        captured = st.session_state.get('captured_text', '')
        if captured:
            st.header(captured)
        else:
            st.caption("No sign translated yet. Upload a video and click '🚀 Analyze Video'.")

    col_btn1, col_btn2, col_btn3 = st.columns(3)
    with col_btn1:
        if st.button("🔊 Speak Word", use_container_width=True):
            speak_text(st.session_state.get("captured_text", ""))

    with col_btn2:
        if st.button("🗑️ Clear Output", key="clear_video_output", use_container_width=True):
            st.session_state.captured_text = ""
            st.rerun()

    with col_btn3:
        if st.button("🏠 Dashboard", key="btn_dashboard_vid", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()


def render_image_upload():
    if not st.session_state.logged_in:
        st.warning("⚠ Please login first.")
        st.stop()

    st.title("🖼️ Image Prediction (CNN)")
    st.write("Upload ASL alphabet images and click **Analyze Images** to predict the synthesized word.")

    if 'image_prediction' not in st.session_state:
        st.session_state.image_prediction = ""

    uploaded_files = st.file_uploader("Choose images...", type=["jpg", "jpeg", "png"], accept_multiple_files=True)

    if uploaded_files:
        thumbnails = generate_thumbnails(uploaded_files)
        if thumbnails:
            st.write(f"Selected **{len(thumbnails)}** image(s):")
            cols = st.columns(min(len(thumbnails), 5) if len(thumbnails) > 0 else 1)
            for i, thumb in enumerate(thumbnails):
                col_idx = i % 5
                with cols[col_idx]:
                    st.image(thumb["image"], caption=thumb["name"], use_container_width=True)

        if st.button("🚀 Analyze Images", type="primary", use_container_width=True):
            with st.spinner("Analyzing image batch via CNN Model..."):
                _, is_success, result_message = process_image_batch_via_api(
                    uploaded_files, 
                    username=st.session_state.current_user
                )

                if is_success:
                    st.session_state.image_prediction = result_message
                    st.success(f"Batch Prediction Complete! Word: **{st.session_state.image_prediction}**")
                    if result_message:
                        st.bar_chart(dict(Counter(result_message)))
                else:
                    st.session_state.image_prediction = ""
                    st.error(result_message)

    st.divider()
    st.subheader("Predicted Alphabet / Word")

    with st.container(border=True):
        predicted = st.session_state.get('image_prediction', '')
        if predicted:
            st.header(predicted)
        else:
            st.caption("No alphabet predicted yet. Upload images and click '🚀 Analyze Images'.")

    col_btn1, col_btn2, col_btn3 = st.columns(3)
    with col_btn1:
        if st.button("🔊 Speak Alphabet", use_container_width=True):
            speak_text(st.session_state.image_prediction)

    with col_btn2:
        if st.button("🗑️ Clear Output", key="clear_img_output", use_container_width=True):
            st.session_state.image_prediction = ""
            st.rerun()

    with col_btn3:
        if st.button("🏠 Dashboard", key="btn_dashboard_img", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
