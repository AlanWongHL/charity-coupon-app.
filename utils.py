import streamlit as st
from database import get_connection

def init_session_state():
    if 'user' not in st.session_state:
        st.session_state.user = None
    if 'cart' not in st.session_state:
        st.session_state.cart = {} # {shop_id: {product_id: {'name': name, 'price': price, 'qty': qty}}}

def login_user(user_id, username, role, district=None, shop_id=None, shop_name=None):
    st.session_state.user = {
        'id': user_id,
        'username': username,
        'role': role,
        'district': district,
        'shop_id': shop_id
    }

def logout_user():
    st.session_state.user = None
    st.session_state.cart = {}
    st.rerun()

def format_currency(amount):
    return f"${amount:,.2f}"
