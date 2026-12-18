import streamlit as st

st.set_page_config(page_title="Foster.ai", page_icon="✋", layout="wide")

from auth import render_auth
from ui import render_dashboard, render_capture, render_image_upload, render_admin

# -----------------------------
# Session State Initialization
# -----------------------------
for k, v in {
    "logged_in": False,
    "current_user": None,
    "hand_sign": None,
    "page": "login",
}.items():
    st.session_state.setdefault(k, v)


def main():
    # ---- Sidebar ----
    st.sidebar.title("User Information")
    if st.session_state.logged_in:
        st.sidebar.success(f"Logged in as {st.session_state.current_user}")
        st.sidebar.write("Hand Sign:", "Captured" if st.session_state.hand_sign is not None else "Not Captured")
    else:
        st.sidebar.info("Guest")

    st.sidebar.divider()
    st.sidebar.subheader("Admin")
    if st.sidebar.button("🛡️ Admin Table", use_container_width=True):
        st.session_state.page = "admin"
        st.rerun()

    for _ in range(14):
        st.sidebar.write("")
        
    if st.session_state.logged_in:
        if st.sidebar.button("🚪 Logout", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.session_state.hand_sign = None
            st.session_state.captured_text = ""
            st.session_state.image_prediction = ""
            st.session_state.page = "login"
            st.rerun()

    # -----------------------------
    # Page Routing
    # -----------------------------
    page = st.session_state.page

    if page in ["login", "signup", "welcome", "auth"]:
        render_auth()
    elif page == "dashboard":
        render_dashboard()
    elif page == "capture":
        render_capture()
    elif page == "image":
        render_image_upload()
    elif page == "admin":
        render_admin()
    else:
        st.error(f"Unknown page: {page}")


if __name__ == '__main__':
    main()
