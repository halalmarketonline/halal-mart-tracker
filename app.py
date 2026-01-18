# ================================================
# Halal Mart Sales & Inventory Tracker (Updated)
# ================================================
# Key Updates in this version:
# 1. Add Customer Sale Changes:
#    - Removed Sale Price Input Mode.
#    - Added fields: Total payment taken from customer, Delivery charges.
#    - Calculate sale_unit_price = (total_payment - delivery_charges) / quantity
#    - Added field: Amount paid to vendor for 10 kg pack to calculate purchase_unit_price = pack_amount / 10
#    - Currency: CNY (RMB), using ¥ symbol.
# 2. Add Vendor Purchase Changes:
#    - Allow purchasing both Chicken Breast and Chicken Legs in one form.
#    - Separate quantities, pack prices (for unit calc), and paid amounts for each.
#    - Display total paid = paid_breast + paid_legs.
#    - Add separate purchase records if both are filled.
# 3. Partners: Hamza (A), Diltaj (B) - Updated labels in UI.
# 4. Currency: All displays use ¥ for CNY.
# ================================================

import streamlit as st
import sqlite3
import pandas as pd
import yaml
from yaml.loader import SafeLoader
import streamlit_authenticator as stauth
from datetime import datetime, timedelta

# Page config
st.set_page_config(page_title="Halal Mart Tracker", layout="wide")

# Load config for authentication
with open('config.yaml') as file:
    config = yaml.load(file, Loader=SafeLoader)

usernames = list(config['credentials']['usernames'].keys())

authenticator = stauth.Authenticate(
    config['credentials'],
    config['cookie']['name'],
    config['cookie']['key'],
    config['cookie']['expiry_days']
)

# Login handling
try:
    authenticator.login(location='main')
except Exception as e:
    st.error(e)

if st.session_state["authentication_status"]:
    st.title("Halal Mart Sales & Inventory Tracker")
    st.write(f"Welcome, {st.session_state['name']}!")

    # ====================
    # Database Class
    # ====================
    class HalalMartDB:
        def __init__(self):
            self.conn = sqlite3.connect('data/halal_mart.db')
            self.create_tables()

        def create_tables(self):
            cursor = self.conn.cursor()
            cursor.execute('''CREATE TABLE IF NOT EXISTS inventory (
                product_type TEXT PRIMARY KEY,
                quantity REAL,
                last_updated TEXT
            )''')
            cursor.execute('''CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_date TEXT,
                product_type TEXT,
                quantity REAL,
                unit_price REAL,
                total_price REAL,
                purchased_by TEXT,
                payment_status TEXT,
                paid_amount REAL
            )''')
            cursor.execute('''CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT,
                order_date TEXT,
                customer_address TEXT,
                product_type TEXT,
                quantity REAL,
                purchase_unit_price REAL,
                purchase_price REAL,
                sale_unit_price REAL,
                sale_price REAL,
                delivery_profit REAL,
                total_profit REAL,
                payment_status TEXT,
                partner_a_profit REAL,
                partner_b_profit REAL,
                received_by TEXT
            )''')

            # Migrations for existing databases
            try:
                cursor.execute("ALTER TABLE purchases ADD COLUMN purchased_by TEXT")
            except:
                pass
            try:
                cursor.execute("ALTER TABLE purchases ADD COLUMN payment_status TEXT")
            except:
                pass
            try:
                cursor.execute("ALTER TABLE sales ADD COLUMN received_by TEXT")
            except:
                pass
            try:
                cursor.execute("ALTER TABLE inventory ADD COLUMN last_updated TEXT")
            except:
                pass
            try:
                cursor.execute("ALTER TABLE purchases ADD COLUMN paid_amount REAL")
            except:
                pass

            self.conn.commit()

        def add_purchase(self, order_date, product_type, quantity, unit_price, purchased_by, payment_status, paid_amount):
            total_price = quantity * unit_price
            cursor = self.conn.cursor()
            cursor.execute('''INSERT INTO purchases (order_date, product_type, quantity, unit_price, total_price, purchased_by, payment_status, paid_amount)
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                           (order_date, product_type, quantity, unit_price, total_price, purchased_by, payment_status, paid_amount))
            # Update inventory
            cursor.execute('''SELECT quantity FROM inventory WHERE product_type=?''', (product_type,))
            row = cursor.fetchone()
            new_qty = (row[0] if row else 0) + quantity
            last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if row:
                cursor.execute('''UPDATE inventory SET quantity=?, last_updated=? WHERE product_type=?''', (new_qty, last_updated, product_type))
            else:
                cursor.execute('''INSERT INTO inventory (product_type, quantity, last_updated) VALUES (?, ?, ?)''', (product_type, new_qty, last_updated))
            self.conn.commit()
            st.success(f"Purchase added: {quantity} kg of {product_type} at unit price ¥{unit_price:.2f}. Paid: ¥{paid_amount:.2f}")

        def add_sale(self, customer_name, order_date, customer_address, product_type, quantity, purchase_unit_price, sale_unit_price, delivery_profit, payment_status, received_by):
            purchase_price = quantity * purchase_unit_price
            sale_price = quantity * sale_unit_price
            total_profit = (sale_price - purchase_price) + delivery_profit
            partner_profit = total_profit / 2
            cursor = self.conn.cursor()
            # Check stock
            cursor.execute('''SELECT quantity FROM inventory WHERE product_type=?''', (product_type,))
            row = cursor.fetchone()
            if row and row[0] < quantity:
                st.error("Not enough stock!")
                return
            cursor.execute('''INSERT INTO sales (customer_name, order_date, customer_address, product_type, quantity, 
                              purchase_unit_price, purchase_price, sale_unit_price, sale_price, delivery_profit, 
                              total_profit, payment_status, partner_a_profit, partner_b_profit, received_by)
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                           (customer_name, order_date, customer_address, product_type, quantity, purchase_unit_price, purchase_price,
                            sale_unit_price, sale_price, delivery_profit, total_profit, payment_status, partner_profit, partner_profit, received_by))
            # Update inventory
            last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute('''UPDATE inventory SET quantity = quantity - ?, last_updated=? WHERE product_type=?''', (quantity, last_updated, product_type))
            self.conn.commit()
            st.success(f"Sale added for {customer_name} on {order_date}. Total profit: ¥{total_profit:.2f}, Hamza/Diltaj: ¥{partner_profit:.2f} each. Received by: {received_by}.")

        def update_purchase(self, id, order_date, product_type, quantity, unit_price, purchased_by, payment_status, paid_amount):
            cursor = self.conn.cursor()
            # Get old data
            cursor.execute('''SELECT product_type, quantity FROM purchases WHERE id=?''', (id,))
            old_row = cursor.fetchone()
            if not old_row:
                st.error("Purchase not found!")
                return
            old_product_type, old_quantity = old_row
            # Reverse old inventory
            cursor.execute('''UPDATE inventory SET quantity = quantity - ? WHERE product_type=?''', (old_quantity, old_product_type))
            # Update purchase
            total_price = quantity * unit_price
            cursor.execute('''UPDATE purchases SET order_date=?, product_type=?, quantity=?, unit_price=?, total_price=?, purchased_by=?, payment_status=?, paid_amount=?
                              WHERE id=?''', (order_date, product_type, quantity, unit_price, total_price, purchased_by, payment_status, paid_amount, id))
            # Apply new inventory
            cursor.execute('''SELECT quantity FROM inventory WHERE product_type=?''', (product_type,))
            row = cursor.fetchone()
            new_qty = (row[0] if row else 0) + quantity
            last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if row:
                cursor.execute('''UPDATE inventory SET quantity=?, last_updated=? WHERE product_type=?''', (new_qty, last_updated, product_type))
            else:
                cursor.execute('''INSERT INTO inventory (product_type, quantity, last_updated) VALUES (?, ?, ?)''', (product_type, new_qty, last_updated))
            self.conn.commit()
            st.success(f"Updated purchase ID {id}.")

        def delete_purchase(self, id):
            cursor = self.conn.cursor()
            cursor.execute('''SELECT product_type, quantity FROM purchases WHERE id=?''', (id,))
            row = cursor.fetchone()
            if not row:
                st.error("Purchase not found!")
                return
            product_type, quantity = row
            cursor.execute('''UPDATE inventory SET quantity = quantity - ? WHERE product_type=?''', (quantity, product_type))
            cursor.execute('''DELETE FROM purchases WHERE id=?''', (id,))
            self.conn.commit()
            st.success(f"Deleted purchase ID {id}.")

        def update_sale(self, id, customer_name, order_date, customer_address, product_type, quantity, purchase_unit_price, sale_unit_price, delivery_profit, payment_status, received_by):
            cursor = self.conn.cursor()
            cursor.execute('''SELECT product_type, quantity FROM sales WHERE id=?''', (id,))
            old_row = cursor.fetchone()
            if not old_row:
                st.error("Sale not found!")
                return
            old_product_type, old_quantity = old_row
            cursor.execute('''UPDATE inventory SET quantity = quantity + ? WHERE product_type=?''', (old_quantity, old_product_type))
            purchase_price = quantity * purchase_unit_price
            sale_price = quantity * sale_unit_price
            total_profit = (sale_price - purchase_price) + delivery_profit
            partner_profit = total_profit / 2
            cursor.execute('''UPDATE sales SET customer_name=?, order_date=?, customer_address=?, product_type=?, quantity=?, 
                              purchase_unit_price=?, purchase_price=?, sale_unit_price=?, sale_price=?, delivery_profit=?, 
                              total_profit=?, payment_status=?, partner_a_profit=?, partner_b_profit=?, received_by=?
                              WHERE id=?''',
                           (customer_name, order_date, customer_address, product_type, quantity, purchase_unit_price, purchase_price,
                            sale_unit_price, sale_price, delivery_profit, total_profit, payment_status, partner_profit, partner_profit, received_by, id))
            cursor.execute('''SELECT quantity FROM inventory WHERE product_type=?''', (product_type,))
            row = cursor.fetchone()
            available = row[0] if row else 0
            if available < quantity:
                st.error("Not enough stock for updated quantity!")
                return
            last_updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute('''UPDATE inventory SET quantity = quantity - ?, last_updated=? WHERE product_type=?''', (quantity, last_updated, product_type))
            self.conn.commit()
            st.success(f"Updated sale ID {id}.")

        def delete_sale(self, id):
            cursor = self.conn.cursor()
            cursor.execute('''SELECT product_type, quantity FROM sales WHERE id=?''', (id,))
            row = cursor.fetchone()
            if not row:
                st.error("Sale not found!")
                return
            product_type, quantity = row
            cursor.execute('''UPDATE inventory SET quantity = quantity + ? WHERE product_type=?''', (quantity, product_type))
            cursor.execute('''DELETE FROM sales WHERE id=?''', (id,))
            self.conn.commit()
            st.success(f"Deleted sale ID {id}.")

        def get_data(self, table):
            return pd.read_sql_query(f"SELECT * FROM {table}", self.conn)

        def get_period_data(self, table, start_date, end_date):
            return pd.read_sql_query(f"SELECT * FROM {table} WHERE order_date BETWEEN ? AND ?", self.conn, params=(start_date, end_date))

    db = HalalMartDB()

    # ====================
    # Main Navigation
    # ====================
    option = st.sidebar.selectbox("Menu", [
        "Dashboard", 
        "Add Vendor Purchase", 
        "Add Customer Sale", 
        "View Inventory", 
        "View Sales History", 
        "View Purchase History", 
        "View Profit Report", 
        "Edit/Delete Purchases", 
        "Edit/Delete Sales", 
        "Weekly Reports", 
        "Monthly Reports"
    ])

    # ====================
    # DASHBOARD
    # ====================
    if option == "Dashboard":
        st.header("Halal Mart Dashboard")
        col1, col2, col3 = st.columns(3)

        sales = db.get_data("sales")
        total_profit = sales['total_profit'].sum() if not sales.empty else 0
        partner_profit = total_profit / 2 if total_profit else 0

        with col1:
            st.metric("Total Profit", f"¥{total_profit:,.2f}")
        with col2:
            st.metric("Hamza Profit", f"¥{partner_profit:,.2f}")
        with col3:
            st.metric("Diltaj Profit", f"¥{partner_profit:,.2f}")

        st.subheader("Current Inventory")
        inv = db.get_data("inventory")
        if not inv.empty:
            st.dataframe(inv.style.format({"quantity": "{:.2f} kg"}), use_container_width=True)
        else:
            st.info("No inventory yet.")

        st.subheader("Recent Sales (Last 5)")
        recent_sales = sales.tail(5) if not sales.empty else pd.DataFrame()
        if not recent_sales.empty:
            st.dataframe(recent_sales[['order_date', 'customer_name', 'total_profit']], use_container_width=True)
        else:
            st.info("No recent sales.")

        st.subheader("Total Chicken Received (All Time)")
        total_received = db.get_data("purchases")['quantity'].sum()
        st.metric("Cumulative from Vendor", f"{total_received:.2f} kg")

    # ====================
    # ADD VENDOR PURCHASE - Updated to handle both products
    # ====================
    elif option == "Add Vendor Purchase":
        st.header("Add Purchase from Vendor")
        order_date = st.date_input("Order Date").strftime("%Y-%m-%d")
        purchased_by = st.selectbox("Purchased By", usernames)
        payment_status = st.selectbox("Payment Status", ["Paid", "Pending", "Partial"])

        st.subheader("Chicken Breast")
        breast_quantity = st.number_input("Chicken Breast Quantity (kg)", min_value=0.0, step=0.1)
        breast_input_mode = st.radio("Chicken Breast Cost Mode", ["Direct Unit Price", "Pack Price (10kg)"], key="breast_mode")
        if breast_input_mode == "Pack Price (10kg)":
            breast_pack_price = st.number_input("Price for Chicken Breast 10kg Pack (CNY)", min_value=0.0, step=0.01)
            breast_unit_price = breast_pack_price / 10 if breast_pack_price > 0 else 0.0
            st.info(f"Calculated Unit Price: ¥{breast_unit_price:.2f}/kg")
        else:
            breast_unit_price = st.number_input("Chicken Breast Unit Price (CNY/kg)", min_value=0.0, step=0.01)
        paid_for_breast = st.number_input("Amount Paid for Chicken Breast (CNY)", min_value=0.0, step=0.01)

        st.subheader("Chicken Legs")
        legs_quantity = st.number_input("Chicken Legs Quantity (kg)", min_value=0.0, step=0.1)
        legs_input_mode = st.radio("Chicken Legs Cost Mode", ["Direct Unit Price", "Pack Price (10kg)"], key="legs_mode")
        if legs_input_mode == "Pack Price (10kg)":
            legs_pack_price = st.number_input("Price for Chicken Legs 10kg Pack (CNY)", min_value=0.0, step=0.01)
            legs_unit_price = legs_pack_price / 10 if legs_pack_price > 0 else 0.0
            st.info(f"Calculated Unit Price: ¥{legs_unit_price:.2f}/kg")
        else:
            legs_unit_price = st.number_input("Chicken Legs Unit Price (CNY/kg)", min_value=0.0, step=0.01)
        paid_for_legs = st.number_input("Amount Paid for Chicken Legs (CNY)", min_value=0.0, step=0.01)

        total_paid = paid_for_breast + paid_for_legs
        st.write(f"Total Amount Paid to Vendor: ¥{total_paid:.2f}")

        if st.button("Add Purchase"):
            added = False
            if breast_quantity > 0 and breast_unit_price > 0:
                db.add_purchase(order_date, "Chicken Breast", breast_quantity, breast_unit_price, purchased_by, payment_status, paid_for_breast)
                added = True
            if legs_quantity > 0 and legs_unit_price > 0:
                db.add_purchase(order_date, "Chicken Legs", legs_quantity, legs_unit_price, purchased_by, payment_status, paid_for_legs)
                added = True
            if not added:
                st.error("Please provide valid inputs for at least one product.")

    # ====================
    # ADD CUSTOMER SALE - Updated as per request
    # ====================
    elif option == "Add Customer Sale":
        st.header("Add Customer Sale")
        customer_name = st.text_input("Customer Name")
        order_date = st.date_input("Order Date").strftime("%Y-%m-%d")
        customer_address = st.text_input("Customer Address")
        product_type = st.selectbox("Product Type", ["Chicken Breast", "Chicken Legs"])
        quantity = st.number_input("Quantity Given to Customer (kg)", min_value=0.0, step=0.1)
        total_payment = st.number_input("Total Payment Taken from Customer (CNY)", min_value=0.0, step=0.01)
        delivery_charges = st.number_input("Delivery Charges Taken from Customer (CNY)", min_value=0.0, step=0.01)
        pack_amount = st.number_input("Amount Paid to Vendor for 10 kg Pack (CNY)", min_value=0.0, step=0.01)
        
        purchase_unit_price = pack_amount / 10 if pack_amount > 0 else 0.0
        sale_unit_price = (total_payment - delivery_charges) / quantity if quantity > 0 and total_payment > 0 else 0.0
        delivery_profit = delivery_charges

        st.info(f"Calculated Purchase Unit Price: ¥{purchase_unit_price:.2f}/kg | Sale Unit Price: ¥{sale_unit_price:.2f}/kg | Delivery Profit: ¥{delivery_profit:.2f}")

        payment_status = st.selectbox("Payment Status", ["Paid", "Pending", "Partial"])
        received_by = st.selectbox("Received By", usernames)

        if st.button("Add Sale"):
            if sale_unit_price == 0 or purchase_unit_price == 0:
                st.error("Please provide valid inputs.")
            else:
                db.add_sale(customer_name, order_date, customer_address, product_type, quantity,
                            purchase_unit_price, sale_unit_price, delivery_profit, payment_status, received_by)

    elif option == "View Inventory":
        st.header("Current Inventory")
        data = db.get_data("inventory")
        if data.empty:
            st.write("No inventory yet.")
        else:
            st.table(data)
            total_received = db.get_data("purchases")['quantity'].sum()
            st.write(f"Total Received Chicken from Vendor (Cumulative): {total_received} kg")

    elif option == "View Sales History":
        st.header("Sales History")
        data = db.get_data("sales")
        if data.empty:
            st.write("No sales yet.")
        else:
            st.dataframe(data)

    elif option == "View Purchase History":
        st.header("Purchase History (from Vendor)")
        data = db.get_data("purchases")
        if data.empty:
            st.write("No purchases yet.")
        else:
            st.dataframe(data)

    elif option == "View Profit Report":
        st.header("Profit Report")
        sales = db.get_data("sales")
        if sales.empty:
            st.write("No profits yet.")
        else:
            total_profit = sales['total_profit'].sum()
            hamza_total = sales['partner_a_profit'].sum()
            diltaj_total = sales['partner_b_profit'].sum()
            st.write(f"Overall Total Profit: ¥{total_profit:.2f}")
            st.write(f"Hamza Total Profit: ¥{hamza_total:.2f}")
            st.write(f"Diltaj Total Profit: ¥{diltaj_total:.2f}")
            st.subheader("Detailed Sales Profits")
            st.dataframe(sales[['order_date', 'customer_name', 'total_profit', 'partner_a_profit', 'partner_b_profit', 'received_by']].rename(columns={'partner_a_profit': 'Hamza Profit', 'partner_b_profit': 'Diltaj Profit'}))

    elif option == "Edit/Delete Purchases":
        st.header("Edit/Delete Purchases")
        data = db.get_data("purchases")
        if data.empty:
            st.write("No purchases yet.")
        else:
            st.dataframe(data)
            purchase_id = st.number_input("Enter Purchase ID to Edit/Delete", min_value=1, step=1)
            action = st.selectbox("Action", ["Edit", "Delete"])
            if action == "Delete":
                if st.button("Confirm Delete"):
                    db.delete_purchase(purchase_id)
            elif action == "Edit":
                row = data[data['id'] == purchase_id]
                if not row.empty:
                    order_date = st.date_input("Order Date", value=datetime.strptime(row['order_date'].values[0], "%Y-%m-%d")).strftime("%Y-%m-%d")
                    product_type = st.selectbox("Product Type", ["Chicken Breast", "Chicken Legs"], index=["Chicken Breast", "Chicken Legs"].index(row['product_type'].values[0]))
                    quantity = st.number_input("Quantity (kg)", value=float(row['quantity'].values[0]), min_value=0.0, step=1.0)
                    unit_price = st.number_input("Unit Price (CNY)", value=float(row['unit_price'].values[0]), min_value=0.0, step=0.01)
                    purchased_by = st.selectbox("Purchased By", usernames, index=usernames.index(row['purchased_by'].values[0] if row['purchased_by'].values[0] else usernames[0]))
                    payment_status = st.selectbox("Payment Status to Vendor", ["Paid", "Pending", "Partial"], index=["Paid", "Pending", "Partial"].index(row['payment_status'].values[0] if row['payment_status'].values[0] else "Pending"))
                    paid_amount = st.number_input("Amount Actually Paid to Vendor (CNY)", value=float(row['paid_amount'].values[0]) if 'paid_amount' in row else 0.0, min_value=0.0, step=0.01)
                    if st.button("Update Purchase"):
                        db.update_purchase(purchase_id, order_date, product_type, quantity, unit_price, purchased_by, payment_status, paid_amount)
                else:
                    st.error("Purchase ID not found!")

    elif option == "Edit/Delete Sales":
        st.header("Edit/Delete Sales")
        data = db.get_data("sales")
        if data.empty:
            st.write("No sales yet.")
        else:
            st.dataframe(data)
            sale_id = st.number_input("Enter Sale ID to Edit/Delete", min_value=1, step=1)
            action = st.selectbox("Action", ["Edit", "Delete"])
            if action == "Delete":
                if st.button("Confirm Delete"):
                    db.delete_sale(sale_id)
            elif action == "Edit":
                row = data[data['id'] == sale_id]
                if not row.empty:
                    customer_name = st.text_input("Customer Name", value=row['customer_name'].values[0])
                    order_date = st.date_input("Order Date", value=datetime.strptime(row['order_date'].values[0], "%Y-%m-%d")).strftime("%Y-%m-%d")
                    customer_address = st.text_input("Customer Address", value=row['customer_address'].values[0])
                    product_type = st.selectbox("Product Type", ["Chicken Breast", "Chicken Legs"], index=["Chicken Breast", "Chicken Legs"].index(row['product_type'].values[0]))
                    quantity = st.number_input("Quantity (kg)", value=float(row['quantity'].values[0]), min_value=0.0, step=1.0)
                    purchase_unit_price = st.number_input("Purchase Unit Price (CNY)", value=float(row['purchase_unit_price'].values[0]), min_value=0.0, step=0.01)
                    sale_unit_price = st.number_input("Sale Unit Price (CNY)", value=float(row['sale_unit_price'].values[0]), min_value=0.0, step=0.01)
                    delivery_profit = st.number_input("Profit from Delivery (CNY)", value=float(row['delivery_profit'].values[0]), min_value=0.0, step=0.01)
                    payment_status = st.selectbox("Payment Status", ["Paid", "Pending", "Partial"], index=["Paid", "Pending", "Partial"].index(row['payment_status'].values[0]))
                    received_by = st.selectbox("Received By (Who Took Payment)", usernames, index=usernames.index(row['received_by'].values[0] if row['received_by'].values[0] else usernames[0]))
                    if st.button("Update Sale"):
                        db.update_sale(sale_id, customer_name, order_date, customer_address, product_type, quantity, purchase_unit_price, sale_unit_price, delivery_profit, payment_status, received_by)
                else:
                    st.error("Sale ID not found!")

    # ====================
    # WEEKLY REPORTS
    # ====================
    elif option == "Weekly Reports":
        st.header("Weekly Reports")
        start_date = st.date_input("Week Start Date")
        end_date = (start_date + timedelta(days=6)).strftime("%Y-%m-%d")  # End of week
        start_date_str = start_date.strftime("%Y-%m-%d")
        st.write(f"Showing data from {start_date_str} to {end_date}")

        purchases = db.get_period_data("purchases", start_date_str, end_date)
        if not purchases.empty:
            st.subheader("Weekly Purchases")
            st.dataframe(purchases)
            total_purchase_cost = purchases['total_price'].sum()
            st.write(f"Total Purchase Cost: ¥{total_purchase_cost:.2f}")
        else:
            st.write("No purchases this week.")

        sales = db.get_period_data("sales", start_date_str, end_date)
        if not sales.empty:
            st.subheader("Weekly Sales")
            st.dataframe(sales)
            total_sales = sales['sale_price'].sum()
            st.write(f"Total Sales Amount: ¥{total_sales:.2f}")
        else:
            st.write("No sales this week.")

        if not sales.empty:
            st.subheader("Weekly Profits")
            total_profit = sales['total_profit'].sum()
            hamza_profit = sales['partner_a_profit'].sum()
            diltaj_profit = sales['partner_b_profit'].sum()
            st.write(f"Total Profit: ¥{total_profit:.2f}")
            st.write(f"Hamza Profit: ¥{hamza_profit:.2f}")
            st.write(f"Diltaj Profit: ¥{diltaj_profit:.2f}")
        else:
            st.write("No profits this week.")

    # ====================
    # MONTHLY REPORTS
    # ====================
    elif option == "Monthly Reports":
        st.header("Monthly Reports")
        year = st.number_input("Year", min_value=2000, max_value=2100, value=datetime.now().year)
        month = st.selectbox("Month", list(range(1, 13)), index=datetime.now().month - 1)
        start_date = f"{year}-{month:02d}-01"
        next_month = month + 1 if month < 12 else 1
        next_year = year if month < 12 else year + 1
        end_date = f"{next_year}-{next_month:02d}-01"
        st.write(f"Showing data from {start_date} to {end_date} (not including {end_date})")

        purchases = db.get_period_data("purchases", start_date, end_date)
        if not purchases.empty:
            st.subheader("Monthly Purchases")
            st.dataframe(purchases)
            total_purchase_cost = purchases['total_price'].sum()
            st.write(f"Total Purchase Cost: ¥{total_purchase_cost:.2f}")
        else:
            st.write("No purchases this month.")

        sales = db.get_period_data("sales", start_date, end_date)
        if not sales.empty:
            st.subheader("Monthly Sales")
            st.dataframe(sales)
            total_sales = sales['sale_price'].sum()
            st.write(f"Total Sales Amount: ¥{total_sales:.2f}")
        else:
            st.write("No sales this month.")

        if not sales.empty:
            st.subheader("Monthly Profits")
            total_profit = sales['total_profit'].sum()
            hamza_profit = sales['partner_a_profit'].sum()
            diltaj_profit = sales['partner_b_profit'].sum()
            st.write(f"Total Profit: ¥{total_profit:.2f}")
            st.write(f"Hamza Profit: ¥{hamza_profit:.2f}")
            st.write(f"Diltaj Profit: ¥{diltaj_profit:.2f}")
        else:
            st.write("No profits this month.")

    authenticator.logout('Logout', 'sidebar')

elif st.session_state["authentication_status"] is False:
    st.error('Username/password is incorrect')

elif st.session_state["authentication_status"] is None:
    st.warning('Please enter your username and password')