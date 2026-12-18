import streamlit as st
import requests

API_BASE_URL = "http://127.0.0.1:5000/api/auth"
API_STATS_URL = "http://127.0.0.1:5000/api/users/stats"


def create_user(username, password):
    try:
        response = requests.post(
            f"{API_BASE_URL}/signup",
            json={"username": username, "password": password},
            timeout=5
        )
        data = response.json()
        return data.get("success", False), data.get("message", "Unknown response.")
    except requests.exceptions.ConnectionError:
        return False, "⚠️ Flask REST Server is not running. Please start `python code/api/api.py`."
    except Exception as e:
        return False, f"Connection error: {e}"


def authenticate_user(username, password):
    try:
        response = requests.post(
            f"{API_BASE_URL}/login",
            json={"username": username, "password": password},
            timeout=5
        )
        data = response.json()
        return data.get("success", False), data.get("message", "Unknown response.")
    except requests.exceptions.ConnectionError:
        return False, "⚠️ Flask REST Server is not running. Please start `python code/api/api.py`."
    except Exception as e:
        return False, f"Connection error: {e}"


def get_user_stats(username):
    """Fetch user-specific usage statistics from Flask REST API."""
    if not username:
        return {"image_predictions": 0, "video_predictions": 0, "total_predictions": 0}
    try:
        response = requests.get(f"{API_STATS_URL}/{username}", timeout=3)
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                return data
        return {"image_predictions": 0, "video_predictions": 0, "total_predictions": 0}
    except Exception:
        return {"image_predictions": 0, "video_predictions": 0, "total_predictions": 0}


def render_auth():
    """Centered card layout with Login and Sign Up tabs using native Streamlit components."""
    col_left, col_center, col_right = st.columns([1, 1.8, 1])

    with col_center:
        st.title("✋ Foster.ai")
        st.caption("ASL SIGN LANGUAGE TO TEXT AND SPEECH TRANSLATOR")

        with st.container(border=True):
            tab_login, tab_signup = st.tabs(["🔐 Login", "📝 Sign Up"])

            with tab_login:
                st.subheader("Welcome Back")
                u = st.text_input("Username", key="auth_login_u")
                p = st.text_input("Password", type="password", key="auth_login_p")
                
                if st.button("Log In", key="btn_login", type="primary", use_container_width=True):
                    if not u or not p:
                        st.error("Please enter both username and password.")
                    else:
                        success, msg = authenticate_user(u, p)
                        if success:
                            st.session_state.logged_in = True
                            st.session_state.current_user = u
                            st.session_state.page = "dashboard"
                            st.rerun()
                        else:
                            st.error(msg)

            with tab_signup:
                st.subheader("Create an Account")
                su_u = st.text_input("Choose Username", key="auth_signup_u")
                su_p = st.text_input("Choose Password", type="password", key="auth_signup_p")
                su_c = st.text_input("Confirm Password", type="password", key="auth_signup_c")

                if st.button("Register Account", key="btn_signup", type="primary", use_container_width=True):
                    if not su_u:
                        st.error("Username is required.")
                    elif not su_p:
                        st.error("Password is required.")
                    elif su_p != su_c:
                        st.error("Passwords do not match.")
                    else:
                        success, msg = create_user(su_u, su_p)
                        if success:
                            st.success(f"{msg} You can now switch to the Login tab.")
                        else:
                            st.error(msg)


# Backward compatibility aliases
def render_welcome():
    render_auth()

def render_login():
    render_auth()

def render_signup():
    render_auth()
