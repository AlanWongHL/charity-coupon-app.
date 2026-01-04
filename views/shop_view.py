import streamlit as st
from database import get_connection
import pandas as pd

def render_shop_view():
    st.title(f"Shop Dashboard")
    shop_id = st.session_state.user['id']
    if st.session_state.user.get('shop_name'):
        st.subheader(f"Welcome, {st.session_state.user['shop_name']}")
    
    tab1, tab2, tab3, tab4 = st.tabs(["Active Orders", "Sales History", "Financials", "Inventory"])
    
    conn = get_connection()
    c = conn.cursor()
    
    # --- TAB 1: ACTIVE ORDERS ---
    with tab1:
        st.header("Order Management")
        
        # Fetch orders for this shop
        c.execute('''
            SELECT o.id, u.username, o.total_amount, o.status, o.timestamp 
            FROM orders o 
            JOIN users u ON o.user_id = u.id 
            WHERE o.shop_id = ? AND o.status != 'Completed'
            ORDER BY o.timestamp ASC
        ''', (shop_id,))
        orders = c.fetchall()
        
        if not orders:
            st.info("No active orders.")
        else:
            for order in orders:
                oid, customer, total, status, timestamp = order
                
                # Visual Status Badge & Action Buttons
                with st.container(border=True):
                    c1, c2, c3 = st.columns([1, 2, 1])
                    
                    with c1:
                        st.subheader(f"#{oid}")
                        st.caption(f"{timestamp}")
                        
                        # Visual Status Badge
                        if status == 'Pending':
                            st.warning(f"🟠 {status}")
                        elif status == 'Confirmed':
                            st.info(f"🔵 {status}")
                        elif status == 'Ready for Pickup':
                            st.success(f"🟢 {status}")
                            
                    with c2:
                        st.write(f"**Customer:** {customer}")
                        
                        # Items
                        c.execute('''
                            SELECT p.name, oi.quantity, oi.price_at_purchase 
                            FROM order_items oi 
                            JOIN products p ON oi.product_id = p.id 
                            WHERE oi.order_id = ?
                        ''', (oid,))
                        items = c.fetchall()
                        for i in items:
                            st.text(f"{i[1]}x {i[0]} (${i[2]:.2f})")
                            
                    with c3:
                        st.metric("Total", f"${total:.2f}")
                        
                        # Workflow Buttons (Strict Scheme)
                        if status == 'Pending':
                            # Next: Confirmed (Blue)
                            if st.button("Confirm Order 🔵", key=f"conf_{oid}"): 
                                c.execute("UPDATE orders SET status = 'Confirmed' WHERE id = ?", (oid,))
                                conn.commit()
                                st.rerun()
                                
                        elif status == 'Confirmed':
                            # Next: Ready (Green)
                            if st.button("Mark Ready 🟢", key=f"ready_{oid}", type="primary"):
                                c.execute("UPDATE orders SET status = 'Ready for Pickup' WHERE id = ?", (oid,))
                                conn.commit()
                                st.rerun()
                                
                        elif status == 'Ready for Pickup':
                            # Next: Completed (Grey/Black items)
                            if st.button("Complete Order ⚫", key=f"comp_{oid}"):
                                c.execute("UPDATE orders SET status = 'Completed', completed_at = CURRENT_TIMESTAMP WHERE id = ?", (oid,))
                                conn.commit()
                                st.rerun()

    # --- TAB 2: SALES HISTORY ---
    with tab2:
        st.header("Sales History Audit")
        c.execute('''
            SELECT o.id, u.username, o.total_amount, o.timestamp, o.completed_at
            FROM orders o 
            JOIN users u ON o.user_id = u.id 
            WHERE o.shop_id = ? AND o.status = 'Completed'
            ORDER BY o.completed_at DESC
        ''', (shop_id,))
        history = c.fetchall()
        
        if history:
            history_data = []
            for h in history:
                oid, customer, total, created_at, completed_at = h
                
                # Get Items for this order
                c.execute('''
                    SELECT p.name, oi.quantity 
                    FROM order_items oi 
                    JOIN products p ON oi.product_id = p.id 
                    WHERE oi.order_id = ?
                ''', (oid,))
                items = c.fetchall()
                item_str = ", ".join([f"{i[0]} ({i[1]})" for i in items])
                
                history_data.append({
                    "Order ID": oid,
                    "Customer": customer,
                    "Items": item_str,
                    "Total": f"${total:.2f}",
                    "Ordered At": created_at,
                    "Picked Up At": completed_at
                })
            
            st.dataframe(pd.DataFrame(history_data), hide_index=True, use_container_width=True)
        else:
            st.info("No completed sales yet.")

    # --- TAB 3: FINANCIALS (NEW) ---
    with tab3:
        st.header("Financial Overview")
        
        # 1. Calculate Unsettled Balance
        c.execute("SELECT SUM(amount) FROM transactions WHERE receiver_id = ? AND type = 'purchase'", (shop_id,))
        total_earnings = c.fetchone()[0] or 0.0
        
        c.execute("SELECT SUM(amount) FROM transactions WHERE receiver_id = ? AND type = 'settlement'", (shop_id,))
        total_settled = c.fetchone()[0] or 0.0
        
        pending = total_earnings - total_settled
        
        c1, c2 = st.columns(2)
        with c1:
            st.metric("Total Earnings (Lifetime)", f"${total_earnings:,.2f}")
        with c2:
            st.metric("Current Unsettled Balance", f"${pending:,.2f}", delta_color="normal")
            
        st.divider()
        st.subheader("Payout History (Settlements)")
        
        c.execute('''
            SELECT timestamp, amount, details 
            FROM transactions 
            WHERE receiver_id = ? AND type = 'settlement' 
            ORDER BY timestamp DESC
        ''', (shop_id,))
        settlements = c.fetchall()
        
        if settlements:
            df_settle = pd.DataFrame(settlements, columns=['Date', 'Amount', 'Details'])
            st.dataframe(df_settle, use_container_width=True)
        else:
            st.info("No settlements received yet.")

    # --- TAB 4: INVENTORY ---
    with tab4:
        st.header("Inventory Management")
        
        # Add New Product Form
        with st.form("add_product"):
            st.subheader("Add New Product")
            c1, c2 = st.columns(2)
            with c1:
                new_name = st.text_input("Product Name")
                new_cat = st.text_input("Category")
            with c2:
                new_price = st.number_input("Price", min_value=0.01, step=0.1)
                new_img = st.text_input("Image URL (Optional)")
            
            submitted = st.form_submit_button("Add Product")
            if submitted and new_name and new_cat:
                c.execute("INSERT INTO products (shop_id, name, category, price, image_url) VALUES (?, ?, ?, ?, ?)",
                          (shop_id, new_name, new_cat, new_price, new_img))
                conn.commit()
                st.success("Product added!")
                st.rerun()

        st.divider()
        
        # Edit Existing
        st.subheader("Current Inventory")
        c.execute("SELECT id, name, category, price, active FROM products WHERE shop_id = ?", (shop_id,))
        products = c.fetchall()
        
        if products:
            df_prods = pd.DataFrame(products, columns=['ID', 'Name', 'Category', 'Price', 'Active'])
            
            edited_df = st.data_editor(
                df_prods, 
                key="inventory_editor", 
                disabled=["ID"], 
                column_config={
                    "Active": st.column_config.CheckboxColumn(
                        "Active", help="Check to make product visible in market", default=True
                    )
                }
            )
            
            if st.button("Save Inventory Changes"):
                # Iterate and update (Naive approach for MVP)
                # In a real app we'd compare changes. Here we just update all active/prices/names.
                # data_editor returns the current state of the dataframe
                
                # We need to iterate over the edited dataframe rows
                for index, row in edited_df.iterrows():
                    c.execute("""
                        UPDATE products 
                        SET name = ?, category = ?, price = ?, active = ? 
                        WHERE id = ? AND shop_id = ?
                    """, (row['Name'], row['Category'], row['Price'], row['Active'], row['ID'], shop_id))
                conn.commit()
                st.success("Inventory updated!")

    conn.close()
