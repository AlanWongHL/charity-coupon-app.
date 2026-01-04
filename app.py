import streamlit as st
from database import get_connection, init_db
from utils import init_session_state, login_user, logout_user
from seed_data import seed_data
from views.admin_view import render_admin_view
from views.shop_view import render_shop_view
from views.user_view import render_user_view

# Page Config
st.set_page_config(page_title="Charity Coupon System", page_icon="🎗️", layout="wide")

# Initialize
init_db()
seed_data()
init_session_state()


# Sidebar: Role Switcher / Login Simulator
with st.sidebar:
    st.title("🔐 Role Switcher")
    
    conn = get_connection()
    c = conn.cursor()
    
    # Get all users for the dropdown
    c.execute("SELECT id, username, role, shop_name, district FROM users ORDER BY role, username")
    all_users = c.fetchall()
    conn.close()
    
    user_options = {f"{u[2].upper()}: {u[1]} ({u[3] if u[3] else u[4] or ''})": u for u in all_users}
    selected_label = st.selectbox("Select User Role to Demo", options=list(user_options.keys()))
    
    if selected_label:
        selected_user = user_options[selected_label]
        # Auto-login on selection change
        if st.session_state.user is None or st.session_state.user['id'] != selected_user[0]:
            login_user(
                user_id=selected_user[0],
                username=selected_user[1],
                role=selected_user[2],
                shop_name=selected_user[3],
                district=selected_user[4]
            )
            st.rerun()

    st.divider()
    if st.session_state.user:
        st.write(f"Logged in as: **{st.session_state.user['username']}**")
        st.caption(f"Role: {st.session_state.user['role']}")

# Main Content Router
if st.session_state.user:
    role = st.session_state.user['role']
    
    if role == 'admin':
        render_admin_view()
    elif role == 'shop':
        render_shop_view()
    elif role == 'beneficiary':
        render_user_view()
    else:
        st.error("Unknown role.")
else:
    st.info("Please select a user from the sidebar to start the demo.")
