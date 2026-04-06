from flask import Flask, request, jsonify, render_template, redirect, url_for, session
import mysql.connector

app = Flask(__name__)
app.secret_key = 'axjfhwic'  # Replace with a secure key

# Connect to your phpMyAdmin database
db = mysql.connector.connect(
    host="localhost",
    user="arun",
    password="arunsql",
    database="try"
)
cursor = db.cursor(dictionary=True)

# Admin login route
@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        admin_id = request.form['admin-id']
        password = request.form['password']

        # Check admin credentials in the database
        cursor.execute("SELECT * FROM admin WHERE id = %s AND password = %s", (admin_id, password))
        admin = cursor.fetchone()

        if admin:
            session['admin_logged_in'] = True
            session['admin_id'] = admin['id']
            return redirect(url_for('dashboard'))
        else:
            return render_template('admin_login.html', error="Invalid Admin ID or Password!")
    return render_template('admin_login.html')

# Admin logout route
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('admin_login'))

# Default route (Redirect to login if not logged in)
@app.route('/')
def home():
    if 'admin_logged_in' in session:
        return redirect(url_for('dashboard'))
    else:
        return redirect(url_for('admin_login'))

# Dashboard route
@app.route('/dashboard')
def dashboard():
    if 'admin_logged_in' in session:
        return render_template('dashboard.html')
    else:
        return redirect(url_for('admin_login'))

# Add doctor route
@app.route('/add-doctor', methods=['POST'])
def add_doctor():
    if 'admin_logged_in' not in session:
        return redirect(url_for('admin_login'))

    doctor_id = request.form['doctor-id']
    name = request.form['doctor-name']
    email = request.form['doctor-email']
    password = request.form['password']

    try:
        cursor.execute(
            "INSERT INTO doctor (id, name, email, password) VALUES (%s, %s, %s, %s)",
            (doctor_id, name, email, password)
        )
        db.commit()
        return jsonify(success=True)
    except Exception as e:
        print(e)
        return jsonify(success=False)

# Get doctors route
@app.route('/get-doctors', methods=['GET'])
def get_doctors():
    if 'admin_logged_in' not in session:
        return redirect(url_for('admin_login'))

    cursor.execute("SELECT id, name, email FROM doctor")
    doctors = cursor.fetchall()
    return jsonify(doctors)

# Delete doctor route
@app.route('/delete-doctor', methods=['GET'])
def delete_doctor():
    if 'admin_logged_in' not in session:
        return redirect(url_for('admin_login'))

    doctor_id = request.args.get('id')

    try:
        cursor.execute("DELETE FROM doctor WHERE id = %s", (doctor_id,))
        db.commit()
        return jsonify(success=True)
    except Exception as e:
        print(e)
        return jsonify(success=False)

if __name__ == '__main__':
    app.run(debug=True)
