import streamlit as st
from database import get_connection
import pandas as pd
import datetime

def render_admin_view():
    st.title("Admin / Funder Dashboard")
    
    tab1, tab2, tab3, tab4 = st.tabs(["User Management", "Audit Logs", "Settlement", "Spending Statistics"])
    
    conn = get_connection()
    c = conn.cursor()

    # --- TAB 1: USER MANAGEMENT (ALLOCATE CREDITS) ---
    with tab1:
        st.header("Bulk Allocate Credits")
        
        # Fetch Beneficiaries
        c.execute("SELECT id, username, balance, district FROM users WHERE role = 'beneficiary'")
        beneficiaries = c.fetchall()
        
        if not beneficiaries:
            st.warning("No beneficiaries found.")
        else:
            df_users = pd.DataFrame(beneficiaries, columns=['ID', 'Username', 'Balance', 'District'])
            st.dataframe(df_users, hide_index=True)
            
            st.subheader("Allocate Funds")
            col1, col2 = st.columns(2)
            with col1:
                target_group = st.radio("Allocation Target", ["All Users", "Select Users", "By District"])
            
            selected_ids = []
            if target_group == "Select Users":
                selected_usernames = st.multiselect("Select Beneficiaries", df_users['Username'].tolist())
                selected_ids = df_users[df_users['Username'].isin(selected_usernames)]['ID'].tolist()
            elif target_group == "By District":
                districts = df_users['District'].unique().tolist()
                selected_district = st.selectbox("Select District", districts)
                selected_ids = df_users[df_users['District'] == selected_district]['ID'].tolist()
            else: # All Users
                selected_ids = df_users['ID'].tolist()
                
            amount = st.number_input("Amount to Allocate ($)", min_value=1.0, value=50.0, step=10.0)
            
            if st.button(f"Allocate ${amount} to {len(selected_ids)} Users"):
                if selected_ids:
                    # Update Balances
                    c.executemany("UPDATE users SET balance = balance + ? WHERE id = ?", 
                                  [(amount, uid) for uid in selected_ids])
                    
                    # Log Transactions
                    timestamp = datetime.datetime.now()
                    transactions = [(None, uid, amount, 'allocation', timestamp, f'Allocated by Admin to {uid}') 
                                    for uid in selected_ids]
                    c.executemany("INSERT INTO transactions (sender_id, receiver_id, amount, type, timestamp, details) VALUES (?, ?, ?, ?, ?, ?)", transactions)
                    
                    conn.commit()
                    st.success(f"Successfully allocated ${amount} to {len(selected_ids)} users!")
                    st.rerun()
                else:
                    st.error("No users selected.")

    # --- TAB 2: AUDIT LOGS ---
    with tab2:
        st.header("Transaction Audit Log")
        
        audit_tab1, audit_tab2 = st.tabs(["Beneficiary Activity", "Shop Settlements"])
        
        with audit_tab1:
            st.subheader("Beneficiary Allocations & Spending")
            # Get Allocation/Purchase (Beneficiary Perspective)
            # Allocation: receiver = user
            # Purchase: sender = user
            c.execute('''
                SELECT 
                    t.timestamp, 
                    COALESCE(u_rcv.username, u_snd.username) as user_name,
                    t.type, 
                    t.amount, 
                    u_shop.shop_name
                FROM transactions t
                LEFT JOIN users u_rcv ON t.receiver_id = u_rcv.id
                LEFT JOIN users u_snd ON t.sender_id = u_snd.id
                LEFT JOIN users u_shop ON t.receiver_id = u_shop.id
                WHERE t.type IN ('allocation', 'purchase')
                ORDER BY t.timestamp DESC
            ''')
            # Query logic needs to be sharper.
            # Allocation: Type='allocation', Rcv=Beneficiary
            # Purchase: Type='purchase', Sender=Beneficiary, Rcv=Shop
            
            # Let's do a tailored query for clarity
            c.execute('''
                SELECT 
                    t.timestamp,
                    CASE WHEN t.type = 'allocation' THEN u_rcv.username ELSE u_snd.username END as user_name,
                    t.type,
                    t.amount,
                    CASE WHEN t.type = 'purchase' THEN u_rcv.shop_name ELSE NULL END as related_shop
                FROM transactions t
                LEFT JOIN users u_rcv ON t.receiver_id = u_rcv.id
                LEFT JOIN users u_snd ON t.sender_id = u_snd.id
                WHERE t.type IN ('allocation', 'purchase')
                ORDER BY t.timestamp DESC
            ''')
            
            data = c.fetchall()
            if data:
                df_bene = pd.DataFrame(data, columns=['Date', 'User Name', 'Type', 'Amount', 'Related Shop'])
                st.dataframe(df_bene, use_container_width=True)
            else:
                st.info("No beneficiary activity yet.")
        
        with audit_tab2:
            st.subheader("Shop Payouts")
            # Settlements: Type='settlement', Rcv=Shop
            # Also Purchases (Earnings): Type='purchase', Rcv=Shop
            c.execute('''
                SELECT 
                    t.timestamp,
                    u_rcv.shop_name,
                    t.type,
                    t.amount,
                    'Paid' -- Since it's a transaction log, it implies it happened
                FROM transactions t
                JOIN users u_rcv ON t.receiver_id = u_rcv.id
                WHERE t.type IN ('settlement') OR (t.type = 'purchase' AND u_rcv.role = 'shop')
                ORDER BY t.timestamp DESC
            ''')
            # Adjusting query based on Request: "Date, Shop Name, Type (Earning/Settlement), Amount, Status"
            # Earning = Purchase transaction. Status for purchase is basically 'Unsettled' until paid? 
            # Actually transaction log is immutable. 
            # Let's list Purchase (Earning) and Settlement (Payout).
            
            data_shop = c.fetchall()
            if data_shop:
                df_shop = pd.DataFrame(data_shop, columns=['Date', 'Shop Name', 'Type', 'Amount', 'Status'])
                st.dataframe(df_shop, use_container_width=True)
            else:
                st.info("No shop activity yet.")

    # --- TAB 3: SETTLEMENT ---
    with tab3:
        st.header("Shop Settlement")
        
        # Calculate Total Sales per Shop
        # We look at orders that are 'Completed' or just all orders? Usually 'Completed' means fulfilled.
        # Let's assume we settle based on transactions of type 'purchase' where receiver is the shop.
        
        # Get Shop List
        c.execute("SELECT id, username, shop_name FROM users WHERE role = 'shop'")
        shops = c.fetchall()
        
        for shop in shops:
            shop_id, shop_username, shop_name = shop
            
            # Total Sales (Credits Spent at this Shop)
            # Find purchase transactions where receiver_id = shop_id
            # But wait, transactions table logic:
            # allocation: sender=None, receiver=User
            # purchase: sender=User, receiver=Shop
            # settlement: sender=None, receiver=Shop (Admin pays Shop)
            
            # 1. Total Earned from Sales
            c.execute("SELECT SUM(amount) FROM transactions WHERE receiver_id = ? AND type = 'purchase'", (shop_id,))
            res = c.fetchone()[0]
            total_sales = res if res else 0.0
            
            # 2. Total Already Settled (Paid by Admin)
            c.execute("SELECT SUM(amount) FROM transactions WHERE receiver_id = ? AND type = 'settlement'", (shop_id,))
            res = c.fetchone()[0]
            total_settled = res if res else 0.0
            
            pending_amount = total_sales - total_settled
            
            with st.container(border=True):
                col1, col2, col3 = st.columns([2, 1, 1])
                with col1:
                    st.subheader(f"{shop_name} ({shop_username})")
                    st.write(f"Total Lifetime Sales: **${total_sales:,.2f}**")
                    st.write(f"Total Settled: **${total_settled:,.2f}**")
                
                with col2:
                    st.metric("Pending Settlement", f"${pending_amount:,.2f}")
                
                with col3:
                    if pending_amount > 0:
                        if st.button(f"Mark Paid", key=f"pay_{shop_id}"):
                            # Create settlement transaction
                            c.execute("INSERT INTO transactions (sender_id, receiver_id, amount, type, details) VALUES (?, ?, ?, ?, ?)",
                                      (st.session_state.user['id'], shop_id, pending_amount, 'settlement', f"Settled by {st.session_state.user['username']}"))
                            conn.commit()
                            st.success(f"Settled ${pending_amount} for {shop_name}")
                            st.rerun()
                    else:
                        st.button("Settled", disabled=True, key=f"settled_{shop_id}")
    
    # --- TAB 4: SPENDING STATISTICS (NEW) ---
    with tab4:
        st.header("Spending Statistics")
        
        # Aggregate Products Sold
        c.execute('''
            SELECT 
                p.name as item_name,
                p.category,
                SUM(oi.quantity) as total_qty,
                SUM(oi.price_at_purchase * oi.quantity) as total_value
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            JOIN orders o ON oi.order_id = o.id
            WHERE o.status != 'Pending' -- Count all confirmed/ready/completed
            GROUP BY p.id
            ORDER BY total_value DESC
        ''')
        stats = c.fetchall()
        
        if stats:
            df_stats = pd.DataFrame(stats, columns=['Item Name', 'Category', 'Total Qty Sold', 'Total Value ($)'])
            st.dataframe(df_stats, use_container_width=True, hide_index=True)
            
            # Charts
            st.divider()
            c1, c2 = st.columns(2)
            with c1:
                st.subheader("Sales by Category")
                cat_df = df_stats.groupby('Category')['Total Value ($)'].sum().reset_index()
                st.bar_chart(cat_df, x='Category', y='Total Value ($)')
        else:
            st.info("No data available for statistics yet.")

    conn.close()
