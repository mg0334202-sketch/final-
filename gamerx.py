import streamlit as st
import pandas as pd
import sqlite3
import hashlib
import re # For email validation
from datetime import datetime

# --- DATABASE SETUP ---
conn = sqlite3.connect('userdata.db', check_same_thread=False)
c = conn.cursor()
# Note: Using EMAIL as the primary key or unique field
c.execute('CREATE TABLE IF NOT EXISTS userstable(email TEXT UNIQUE, password TEXT, currency TEXT)')
c.execute('CREATE TABLE IF NOT EXISTS expensestable(email TEXT, item TEXT, cost REAL, date TEXT)')
conn.commit()

# --- FUNCTIONS ---
def make_hashes(password):
    return hashlib.sha256(str.encode(password)).hexdigest()

def check_email(email):
    # Regex to make sure the email is valid (has @ and .com)
    regex = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    return re.fullmatch(regex, email)

def login_user(email, password):
    c.execute('SELECT * FROM userstable WHERE email =? AND password =?', (email, password))
    return c.fetchone()

# --- UI SETUP ---
st.set_page_config(page_title="Professional Expense Hero", page_icon="📧")

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_email = ""
    st.session_state.currency = "$"

# --- MAIN APP ---
if not st.session_state.logged_in:
    st.title("📧 Secure Expense Tracker")
    st.subheader("Login with your Email")
    choice = st.sidebar.selectbox("Action", ["Login", "Register"])

    if choice == "Login":
        email = st.sidebar.text_input("Email Address")
        passwd = st.sidebar.text_input("Password", type='password')
        if st.sidebar.button("Login"):
            result = login_user(email, make_hashes(passwd))
            if result:
                st.session_state.logged_in = True
                st.session_state.user_email = email
                st.session_state.currency = result[2] if result[2] else "$"
                st.rerun()
            else:
                st.sidebar.error("❌ Invalid Email or Password")
    else:
        new_email = st.sidebar.text_input("Enter your Email")
        new_passwd = st.sidebar.text_input("Create Password", type='password')
        if st.sidebar.button("Create Account"):
            if check_email(new_email):
                try:
                    c.execute('INSERT INTO userstable(email, password, currency) VALUES (?,?,?)', 
                              (new_email, make_hashes(new_passwd), "$"))
                    conn.commit()
                    st.sidebar.success("✅ Account created! Please Login.")
                except sqlite3.IntegrityError:
                    st.sidebar.error("⚠️ This email is already registered! Please Login.")
            else:
                st.sidebar.error("❌ Please enter a valid email address.")

else:
    # --- LOGGED IN AREA ---
    st.sidebar.title(f"👤 {st.session_state.user_email}")
    
    # Currency Settings
    currencies = ["$", "₹", "£", "€", "¥", "₱", "RM", "AED", "SAR"]
    selected_curr = st.sidebar.selectbox("Currency", currencies, 
                                         index=currencies.index(st.session_state.currency))
    
    if selected_curr != st.session_state.currency:
        c.execute('UPDATE userstable SET currency = ? WHERE email = ?', (selected_curr, st.session_state.user_email))
        conn.commit()
        st.session_state.currency = selected_curr
        st.rerun()

    st.title(f"My Expenses ({st.session_state.currency})")

    # Fast Entry Form
    with st.form("expense_form", clear_on_submit=True):
        col1, col2 = st.columns([2, 1])
        with col1:
            item = st.text_input("What did you buy?")
        with col2:
            price = st.number_input("Cost", min_value=0.0, step=0.01)
        
        if st.form_submit_button("Quick Save"):
            if item and price > 0:
                today = datetime.now().strftime("%Y-%m-%d")
                c.execute('INSERT INTO expensestable(email, item, cost, date) VALUES (?,?,?,?)', 
                          (st.session_state.user_email, item, price, today))
                conn.commit()
                st.toast("✅ Saved!")
                st.rerun()

    st.write("---")
    # History and Data Management
    c.execute('SELECT rowid, item, cost, date FROM expensestable WHERE email =? ORDER BY rowid DESC', (st.session_state.user_email,))
    data = c.fetchall()
    
    if data:
        df = pd.DataFrame(data, columns=["ID", "Item", "Cost", "Date"])
        st.metric("Total Spent", f"{st.session_state.currency} {df['Cost'].sum():,.2f}")
        
        st.write("### Recent Activity")
        st.dataframe(df[["Item", "Cost", "Date"]], use_container_width=True)

        # DELETE SECTION
        with st.expander("🗑️ Delete Mistakes"):
            item_to_del = st.selectbox("Select item to delete", df['Item'].tolist())
            if st.button("Delete Selected Item"):
                c.execute('DELETE FROM expensestable WHERE email=? AND item=?', (st.session_state.user_email, item_to_del))
                conn.commit()
                st.success("Item deleted!")
                st.rerun()
        
    if st.sidebar.button("Logout"):
        st.session_state.logged_in = False
        st.rerun()
