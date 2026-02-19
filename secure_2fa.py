import pymysql
import bcrypt
import pyotp
import random
import smtplib
from email.mime.text import MIMEText
import tkinter as tk
from tkinter import messagebox

# ---------- CONFIG ----------
# Database credentials
DB_HOST = "localhost"
DB_USER = "root"
DB_PASS = "2005"
DB_NAME = "secure_2fa"

# Gmail credentials (App Password required)
EMAIL_ADDRESS = 'riturajj2005@gmail.com'  # <- your Gmail
EMAIL_PASSWORD = 'aeuh rtxh zldj xosh'    # <- App password, not Gmail login
SMTP_SERVER = 'smtp.gmail.com'
SMTP_PORT = 587

# ---------- DATABASE ----------
def connect_db():
    try:
        conn = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, db=DB_NAME)
        return conn
    except pymysql.MySQLError as e:
        messagebox.showerror("Database Error", str(e))
        return None

# ---------- SECURITY ----------
def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode()

def check_password(password, hashed):
    return bcrypt.checkpw(password.encode(), hashed.encode())

def generate_totp(secret):
    return pyotp.TOTP(secret).now()

def generate_otp():
    return str(random.randint(100000, 999999))

# ---------- EMAIL ----------
def send_email(recipient, otp):
    try:
        msg = MIMEText(f"Your OTP is: {otp}")
        msg['Subject'] = 'Your OTP Code'
        msg['From'] = EMAIL_ADDRESS
        msg['To'] = recipient

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.sendmail(msg['From'], [msg['To']], msg.as_string())
        server.quit()
        print("Email sent successfully!")
    except Exception as e:
        print("Email sending failed:", e)
        messagebox.showerror("Email Error", f"Failed to send email: {e}")

# ---------- OTP ----------
def store_otp(user_id, otp, conn):
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO otp_codes (user_id, otp_code, expiry) VALUES (%s, %s, NOW() + INTERVAL 5 MINUTE)",
                (user_id, otp)
            )
            conn.commit()
    except pymysql.MySQLError as e:
        messagebox.showerror("OTP Store Error", str(e))

def verify_otp(user_id, entered_otp, conn):
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT otp_code FROM otp_codes WHERE user_id = %s AND expiry > NOW()", (user_id,))
            result = cursor.fetchone()
            if result and result[0] == entered_otp:
                return True
    except pymysql.MySQLError as e:
        messagebox.showerror("OTP Verification Error", str(e))
    return False

# ---------- UI ----------
def register_user(username, password, email, conn):
    try:
        with conn.cursor() as cursor:
            hashed = hash_password(password)
            secret_key = pyotp.random_base32()
            twofa_method = 'email'
            cursor.execute(
                "INSERT INTO users (username, password_hash, email, twofa_method, secret_key) VALUES (%s, %s, %s, %s, %s)",
                (username, hashed, email, twofa_method, secret_key)
            )
            conn.commit()
            messagebox.showinfo("Success", "User registered successfully!")
    except pymysql.MySQLError as e:
        messagebox.showerror("Registration Failed", str(e))

def register_screen():
    def register():
        username = entry_username.get()
        password = entry_password.get()
        email = entry_email.get()
        if not (username and password and email):
            messagebox.showwarning("Missing Fields", "All fields are required.")
            return
        register_user(username, password, email, conn)

    win = tk.Toplevel(root)
    win.title("Register")
    win.configure(bg="#f0f4f8")

    tk.Label(win, text="Username:", bg="#f0f4f8").pack(pady=2)
    entry_username = tk.Entry(win, font=("Arial", 12))
    entry_username.pack(pady=2)

    tk.Label(win, text="Password:", bg="#f0f4f8").pack(pady=2)
    entry_password = tk.Entry(win, show='*', font=("Arial", 12))
    entry_password.pack(pady=2)

    tk.Label(win, text="Email:", bg="#f0f4f8").pack(pady=2)
    entry_email = tk.Entry(win, font=("Arial", 12))
    entry_email.pack(pady=2)

    tk.Button(win, text="Register", command=register, **button_style).pack(pady=10)

def login_screen():
    def login():
        username = entry_username.get()
        password = entry_password.get()

        with conn.cursor() as cursor:
            cursor.execute("SELECT id, password_hash, email, twofa_method, secret_key FROM users WHERE username = %s", (username,))
            row = cursor.fetchone()

            if row:
                user_id, hashed, email, method, secret_key = row
                if not check_password(password, hashed):
                    messagebox.showerror("Login Failed", "Incorrect password.")
                    return

                otp = generate_otp() if method == "email" else generate_totp(secret_key)
                if method == "email":
                    send_email(email, otp)

                store_otp(user_id, otp, conn)

                def verify():
                    entered = entry_otp.get()
                    if verify_otp(user_id, entered, conn):
                        messagebox.showinfo("Login Success", "Welcome!")
                        otp_win.destroy()
                        login_win.destroy()
                    else:
                        messagebox.showerror("Error", "Invalid OTP!")

                otp_win = tk.Toplevel(root)
                otp_win.title("Enter OTP")
                otp_win.configure(bg="#f0f4f8")

                tk.Label(otp_win, text="Enter OTP:", bg="#f0f4f8").pack(pady=5)
                entry_otp = tk.Entry(otp_win, font=("Arial", 12))
                entry_otp.pack(pady=5)

                tk.Button(otp_win, text="Verify", command=verify, **button_style).pack(pady=10)
            else:
                messagebox.showerror("Login Failed", "User not found.")

    login_win = tk.Toplevel(root)
    login_win.title("Login")
    login_win.configure(bg="#f0f4f8")

    tk.Label(login_win, text="Username:", bg="#f0f4f8").pack(pady=2)
    entry_username = tk.Entry(login_win, font=("Arial", 12))
    entry_username.pack(pady=2)

    tk.Label(login_win, text="Password:", bg="#f0f4f8").pack(pady=2)
    entry_password = tk.Entry(login_win, show="*", font=("Arial", 12))
    entry_password.pack(pady=2)

    tk.Button(login_win, text="Login", command=login, **button_style).pack(pady=10)

def on_close():
    if conn:
        conn.close()
    root.destroy()

# ---------- MAIN ----------
conn = connect_db()
root = tk.Tk()
root.title("Secure 2FA System")
root.geometry("350x250")
root.configure(bg="#f0f4f8")
root.protocol("WM_DELETE_WINDOW", on_close)

button_style = {
    "font": ("Arial", 12),
    "bg": "#4CAF50",
    "fg": "white",
    "width": 20,
    "bd": 0,
    "relief": "ridge"
}

tk.Label(root, text="Secure 2FA System", font=("Arial", 18, "bold"), bg="#f0f4f8", fg="#333").pack(pady=20)
tk.Button(root, text="Register", command=register_screen, **button_style).pack(pady=5)
tk.Button(root, text="Login", command=login_screen, **button_style).pack(pady=5)

root.mainloop()
