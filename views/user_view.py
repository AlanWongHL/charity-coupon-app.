import streamlit as st
from database import get_connection
from utils import format_currency
import pandas as pd
import datetime

def render_user_view():
    st.title("Beneficiary Marketplace")
    
    conn = get_connection()
    c = conn.cursor()
    
    # 1. Balance Display
    user_id = st.session_state.user['id']
    c.execute("SELECT balance, district FROM users WHERE id = ?", (user_id,))
    res = c.fetchone()
    balance = res[0]
    user_district = res[1]
    
    # Header Metrics
    col1, col2 = st.columns([3, 1])
    with col1:
        st.metric(label="Your Wallet Balance", value=format_currency(balance))
    with col2:
        st.caption(f"📍 {user_district}")

    # Initialize View State if not set
    if 'current_view' not in st.session_state:
        st.session_state.current_view = 'marketplace' # marketplace, cart, orders
    if 'selected_shop_id' not in st.session_state:
        st.session_state.selected_shop_id = None
        
    tab1, tab2, tab3 = st.tabs(["🛍️ Marketplace", "🛒 My Cart", "📦 My Orders"])
    
    # --- TAB 1: MARKETPLACE ---
    with tab1:
        # Navigation: All Shops vs Single Shop
        if st.session_state.selected_shop_id is None:
            # === VIEW A: ALL SHOPS / CATEGORIES ===
            st.subheader("Explore Shops")
            
            # 1. Filter by Category (Global)
            c.execute("SELECT DISTINCT category FROM products")
            categories = [row[0] for row in c.fetchall()]
            filter_category = st.multiselect("Filter by Category", categories)
            
            # Query Products (All active)
            query = '''
                SELECT p.id, p.name, p.category, p.price, p.image_url, u.shop_name, u.district, p.shop_id
                FROM products p
                JOIN users u ON p.shop_id = u.id
                WHERE p.active = 1
            '''
            params = []
            
            if filter_category:
                query += " AND p.category IN ({})".format(','.join(['?']*len(filter_category)))
                params.extend(filter_category)
                
            c.execute(query, params)
            products = c.fetchall()
            
            # --- Shop List (Quick Access) ---
            st.markdown("#### Only want to see a specific shop?")
            c.execute("SELECT id, shop_name, district FROM users WHERE role='shop'")
            shops = c.fetchall()
            shop_cols = st.columns(len(shops) if len(shops) <= 5 else 5) # limit cols
            for i, s in enumerate(shops):
                with shop_cols[i % 5]:
                    if st.button(f"🏠 {s[1]}\n({s[2]})", key=f"visit_{s[0]}"):
                        st.session_state.selected_shop_id = s[0]
                        st.rerun()
            st.divider()

        else:
            # === VIEW B: SHOP DETAIL ===
            shop_id = st.session_state.selected_shop_id
            c.execute("SELECT shop_name, district FROM users WHERE id = ?", (shop_id,))
            shop_info = c.fetchone()
            
            if st.button("← Back to All Shops"):
                st.session_state.selected_shop_id = None
                st.rerun()
                
            st.title(f"🏠 {shop_info[0]}")
            st.caption(f"Located in {shop_info[1]}")
            
            # Query Products (Specific Shop)
            query = '''
                SELECT p.id, p.name, p.category, p.price, p.image_url, u.shop_name, u.district, p.shop_id
                FROM products p
                JOIN users u ON p.shop_id = u.id
                WHERE p.active = 1 AND p.shop_id = ?
            '''
            products = c.execute(query, (shop_id,)).fetchall()

        # === RENDER PRODUCTS (GRID) ===
        if not products:
            st.info("No products found.")
        else:
            cols = st.columns(3)
            for idx, p in enumerate(products):
                pid, name, cat, price, img_url, shop_name, district, sid = p
                
                with cols[idx % 3]:
                    with st.container(border=True):
                        # Fixed height image area (simulated by ratio)
                        if img_url:
                            st.image(img_url, use_container_width=True)
                        else:
                            st.image("https://via.placeholder.com/300x200?text=No+Image", use_container_width=True)
                        
                        st.markdown(f"**{name}**")
                        st.caption(f"{cat} • {shop_name}")
                        st.write(f"**${price:.2f}**")
                        
                        # Quantity Selector State
                        qty_key = f"qty_{pid}"
                        if qty_key not in st.session_state:
                            st.session_state[qty_key] = 1
                            
                        # Quantity Controls
                        qc1, qc2, qc3 = st.columns([1, 1, 3])
                        with qc1:
                            if st.button("−", key=f"dec_{pid}"):
                                if st.session_state[qty_key] > 1:
                                    st.session_state[qty_key] -= 1
                                    st.rerun()
                        with qc2:
                            st.markdown(f"<div style='text-align: center; line-height: 2.3;'>{st.session_state[qty_key]}</div>", unsafe_allow_html=True)
                        with qc3:
                            if st.button("+", key=f"inc_{pid}"):
                                st.session_state[qty_key] += 1
                                st.rerun()
                        
                        # Add Button
                        current_qty = st.session_state[qty_key]
                        total_price = price * current_qty
                        
                        if st.button(f"Add {current_qty} for ${total_price:.2f}", key=f"add_{pid}", type="primary", use_container_width=True):
                             # Add to Session State Cart
                            if sid not in st.session_state.cart:
                                st.session_state.cart[sid] = {}
                            
                            shop_cart = st.session_state.cart[sid]
                            if pid in shop_cart:
                                shop_cart[pid]['qty'] += current_qty
                            else:
                                shop_cart[pid] = {'name': name, 'price': price, 'qty': current_qty, 'shop_name': shop_name}
                            
                            st.toast(f"Added {current_qty}x {name} to cart!", icon="🛒")
                            # Reset qty
                            st.session_state[qty_key] = 1

    # --- TAB 2: CART ---
    with tab2:
        st.header("Your Cart")
        
        if not st.session_state.cart:
            st.info("Your cart is empty. Go shopping!")
        else:
            total_cart_value = 0
            
            # Iterate through shops in cart
            for shop_id, items in list(st.session_state.cart.items()): # list() to allow modification
                if not items: continue
                
                # Get Shop Name from first item
                first_item = next(iter(items.values()))
                shop_name = first_item['shop_name']
                
                with st.expander(f"🛒 Order from {shop_name}", expanded=True):
                    shop_total = 0
                    
                    # Create a DF for display
                    cart_data = []
                    for pid, details in items.items():
                        line_total = details['price'] * details['qty']
                        shop_total += line_total
                        cart_data.append({
                            "Product": details['name'],
                            "Price": f"${details['price']:.2f}",
                            "Qty": details['qty'],
                            "Total": f"${line_total:.2f}"
                        })
                    
                    st.dataframe(pd.DataFrame(cart_data), hide_index=True, use_container_width=True)
                    st.write(f"**Subtotal: ${shop_total:.2f}**")
                    total_cart_value += shop_total
                    
                    # Checkout
                    if st.button(f"Pay ${shop_total:.2f} to {shop_name}", key=f"pay_shop_{shop_id}"):
                        if balance >= shop_total:
                            # 1. Deduct Balance
                            new_balance = balance - shop_total
                            c.execute("UPDATE users SET balance = ? WHERE id = ?", (new_balance, user_id))
                            
                            # 2. Create Order
                            c.execute("INSERT INTO orders (user_id, shop_id, total_amount, status) VALUES (?, ?, ?, 'Pending')",
                                      (user_id, shop_id, shop_total))
                            order_id = c.lastrowid
                            
                            # 3. Items and Trans
                            for pid, details in items.items():
                                c.execute("INSERT INTO order_items (order_id, product_id, quantity, price_at_purchase) VALUES (?, ?, ?, ?)",
                                          (order_id, pid, details['qty'], details['price']))
                            
                            c.execute("INSERT INTO transactions (sender_id, receiver_id, amount, type, details) VALUES (?, ?, ?, 'purchase', ?)",
                                      (user_id, shop_id, shop_total, f"Order #{order_id} at {shop_name}"))
                            
                            conn.commit()
                            del st.session_state.cart[shop_id]
                            st.balloons()
                            st.success(f"Order #{order_id} placed! It is now PENDING confirmation by the shop.")
                            st.rerun()
                        else:
                            st.error(f"Insufficient funds! Needed: ${shop_total:.2f}, Have: ${balance:.2f}")

    # --- TAB 3: MY ORDERS (NEW) ---
    with tab3:
        st.header("My Orders")
        
        c.execute('''
            SELECT o.id, u.shop_name, o.total_amount, o.status, o.timestamp 
            FROM orders o
            JOIN users u ON o.shop_id = u.id
            WHERE o.user_id = ?
            ORDER BY o.timestamp DESC
        ''', (user_id,))
        orders = c.fetchall()
        
        if not orders:
            st.info("No past orders.")
        else:
            for order in orders:
                oid, s_name, total, status, ts = order
                
                # Get Items logic
                c.execute('''
                    SELECT p.name, oi.quantity 
                    FROM order_items oi 
                    JOIN products p ON oi.product_id = p.id 
                    WHERE oi.order_id = ?
                ''', (oid,))
                items = c.fetchall()
                item_summary = ", ".join([f"{i[1]}x {i[0]}" for i in items])
                
                with st.expander(f"Order #{oid} - {status} - Total: ${total:.2f}", expanded=True):
                    
                    # Status Icon Header (Strict Color Scheme)
                    if status == 'Pending': 
                        st.warning(f"🟠 **Pending**: Waiting for shop confirmation.")
                    elif status == 'Confirmed': 
                        st.info(f"🔵 **Confirmed**: Being prepared by {s_name}.")
                    elif status == 'Ready for Pickup': 
                        st.success(f"🟢 **Ready for Pickup**: Please collect at {s_name}.")
                    elif status == 'Completed': 
                        # Grey representation
                        st.markdown(
                            """
                            <div style="padding: 10px; border-radius: 5px; background-color: #f0f2f6; color: #31333F; border: 1px solid #d6d6d8;">
                                ⚫ <b>Completed</b>: Order finished.
                            </div>
                            """, 
                            unsafe_allow_html=True
                        )
                    
                    st.write(f"**Shop:** {s_name}")
                    st.write(f"**Items:** {item_summary}")
                    st.caption(f"Ordered on: {ts}")
    
    conn.close()

