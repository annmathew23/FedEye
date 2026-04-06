import os
import uuid
import mysql.connector
from flask import Flask, render_template, request, redirect,jsonify,url_for,session,make_response,flash
from inference import get_prediction
from commons import transform_image
from twilio.rest import Client  # Import Twilio client for sending SMS
from mysql.connector import Error  # Import to handle MySQL errors
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)

app.secret_key = 'axjfhwic'  # Replace with a secure key

print(app.url_map)

# MySQL connection setup
def get_db_connection():
    connection = mysql.connector.connect(
        host='localhost',  # Update with your host if necessary
        user='root',       # Update with your MySQL username
        password='',  # Update with your MySQL password
        database='try'  # Replace with your database name
    )
    return connection

#connection = get_db_connection()
#cursor = connection.cursor(dictionary=True)
#from flask import jsonify

#from PIL import Image

@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        try:
            email = session['email']
            image = request.files.get('image')

            if not image or not email:
                return jsonify({"error": "Email and image are required!"}), 400

            # Save the image with a unique file name
            upload_folder = 'static/uploads'
            os.makedirs(upload_folder, exist_ok=True)

            # Generate a unique file name
            unique_filename = f"{uuid.uuid4().hex}_{image.filename}"
            image_path = os.path.join(upload_folder, unique_filename)
            image.save(image_path)

            # Save or update the image in the database
            connection = get_db_connection()
            cursor = connection.cursor()

            # Check if an image already exists for this email
            cursor.execute("SELECT image_path FROM image WHERE email = %s", (email,))
            existing_image = cursor.fetchone()

            if existing_image:
                # Delete the old image file
                old_image_path = existing_image[0]
                if os.path.exists(old_image_path):
                    os.remove(old_image_path)

                # Update the database with the new image path
                cursor.execute("UPDATE image SET image_path = %s WHERE email = %s", (image_path, email))
            else:
                # Insert the new image into the database
                cursor.execute("INSERT INTO image (image_path, email) VALUES (%s, %s)", (image_path, email))

            connection.commit()
            cursor.close()
            connection.close()

            return jsonify({"message": "Image uploaded successfully!"}), 200

        except Exception as e:
            return jsonify({"error": f"An error occurred: {str(e)}"}), 500

    # GET request: Render the upload page
    return render_template('upload_page.html')




@app.route('/get_profile_image', methods=['GET'])
def get_profile_image():
    # Fetch the logged-in user's email from the session
    email = session.get('email')

    if not email:
        return jsonify({'error': 'User not authenticated'}), 401

    try:
        # Query the database for the image path associated with the email
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT image_path FROM image WHERE email = %s", (email,))
        result = cursor.fetchone()
        cursor.close()
        connection.close()

        if not result or not result['image_path']:
            return jsonify({'error': 'No image found'}), 404

        # Return the image path as a response
        return jsonify({'imageUrl': result['image_path']})
    except Error as e:
        return jsonify({'error': f'Database error: {str(e)}'}), 500



@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response



# Twilio configuration (replace with your credentials)
TWILIO_ACCOUNT_SID =os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = '+12183806466'

client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

# Patient ID counter (simulating database auto-increment)
PATIENT_ID_FILE = "patient_id_counter.txt"

def get_next_patient_id():
    """Generate the next unique patient ID."""
    if not os.path.exists(PATIENT_ID_FILE):
        with open(PATIENT_ID_FILE, "w") as file:
            file.write("1001")  # Start ID from 1001
    with open(PATIENT_ID_FILE, "r") as file:
        current_id = int(file.read().strip())
    next_id = current_id + 1
    with open(PATIENT_ID_FILE, "w") as file:
        file.write(str(next_id))
    return current_id

@app.route('/diagnose', methods=['GET', 'POST'])
def upload_file():
    if request.method == 'POST':
        if 'file' not in request.files:
            return redirect(request.url)
        file = request.files.get('file')
        if not file:
            return
        img_bytes = file.read()
        file_tensor = transform_image(image_bytes=img_bytes)
        class_name = get_prediction(file_tensor)
        session['class_name']=class_name
        print(class_name)
        return render_template('result.html', class_name=class_name)
    print(class_name)
    return render_template('index.html')



@app.route('/show_severe_cases', methods=['GET', 'POST'])
def show_severe_cases():
    """
    Fetch patients with severe diabetic retinopathy cases from the database.
    """
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)  # Fetch results as dictionaries for easy templating
    email = session['email']
    try:
        # Query to fetch names and severity of test results marked as 'Severe'
        query = "SELECT name, result FROM student WHERE result = %s AND email = %s"
        cursor.execute(query, ('Severe DR', email))
        severe_cases = cursor.fetchall()  # Fetch all matching records
        
        # Render the results on the frontend
        return render_template('severe_cases.html', severe_cases=severe_cases)
    except mysql.connector.Error as e:  # Use mysql.connector.Error to handle database exceptions
        return render_template('popup.html', message=f"Database error: {e}")
    finally:
        cursor.close()
        connection.close()



# Route for View All Patients
@app.route('/view_all_patients', methods=['POST'])
def view_all_patients():
    # Connect to the database
    email=session['email']
    connection = get_db_connection()
    cursor=connection.cursor()
# Query to fetch data filtered by email
    query = "SELECT * FROM student WHERE email = %s"  # Replace 'email' with your actual column name
    cursor.execute(query, (email,))
    data = cursor.fetchall()
    cursor.close()
    # Render the data or return JSON
    return render_template('view_all.html', patients=data)

#admin-login route
@app.route('/admin--login', methods=['POST'])
def admin__login():
    if request.method == 'POST':
        admin_id = request.form.get('admin-id')  # Corrected to 'admin-id' from the form field name
        password = request.form.get('password')  # No changes needed here
        
        # Check admin credentials in the database
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM admin WHERE id = %s AND password = %s", (admin_id, password))
        admin = cursor.fetchone()

        if admin:
            session['admin_logged_in'] = True
            session['admin_id'] = admin['id']
            return redirect(url_for('dashboard'))
        else:
            cursor.close()
            connection.close()
            #return render_template('admin_login.html', error="Invalid Admin ID or Password!")
            return render_template('admin_popup.html', message="Invalid Admin ID or Password!")

    return render_template('admin_login.html')


@app.route('/doctor-login', methods=['POST'])
def doctor_login():
    return render_template('doctor_login.html')

@app.route('/admin-login', methods=['POST'])
def admin_login():
    return render_template('admin_login.html')


# Doctor Login Route
@app.route('/dlogin', methods=['POST'])
def dlogin():
    if request.method == 'POST':
        username = request.form.get('username')  # Get 'id' from the form
        password = request.form.get('password')  # Get 'password' from the form
        
        # Connect to the database
        connection = get_db_connection()  # Function to establish DB connection
        cursor = connection.cursor(dictionary=True)  # Use a dictionary cursor
        
        # Check doctor credentials in the database
        cursor.execute("SELECT * FROM doctor WHERE email = %s AND password = %s", (username, password))
        doctor = cursor.fetchone()

        if doctor:
            # Credentials are correct
            session['doctor_logged_in'] = True
            session['email'] = doctor['email']
            print(f"Email stored in session: {session['email']}")
            return redirect(url_for('index'))  # Redirect to the doctor's dashboard or relevant page
        else:
            # Credentials are invalid
            cursor.close()
            connection.close()
            return render_template('doctor_popup.html', message="Invalid Doctor ID or Password!")
    
    return render_template('doctor_login.html')


#Route to serve index.html
@app.route('/index.html')
def index():
   return render_template('index.html')

@app.route('/doctor_back')
def doctor_back():
    return render_template('doctor_login.html')

@app.route('/admin_back')
def admin_back():
    return render_template('admin_login.html')

# Admin logout route
@app.route('/logout/', methods=['GET', 'POST'])
def logout():
    session.clear()
    return render_template('admin_login.html')


# Dashboard route
@app.route('/dashboard')
def dashboard():
    if 'admin_logged_in' in session:
        return render_template('dashboard.html')
    #if 'admin_id' in session:
        #print(session['admin_id'])
    else:
        return redirect(url_for('admin_login'))

# Email configuration
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "project10777@gmail.com"  # Replace with your email
SENDER_PASSWORD = "apby wplu vfos fbst"  # Replace with your email password (use app password for Gmail)


#Add doctor
@app.route('/add-doctor', methods=['POST'])
def add_doctor():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    # Ensure the admin is logged in
    if 'admin_logged_in' not in session:
        return redirect(url_for('admin_login'))

    # Get form data
    doctor_id = request.form['doctor-id']
    name = request.form['doctor-name']
    email = request.form['doctor-email']
    password = request.form['password']
    #admin_id = request.form['admin-id']  # New field for admin ID

    # Get the admin ID from the session
    #admin_id = session['admin_id']  # Assuming this stores the logged-in admin's ID
     # Get the logged-in admin's ID
    admin_id = session.get('admin_id')

    print(doctor_id)
    print(name)
    print(email)
    print(password)
    print(admin_id)
    #print(admin_id)

    try:
        # Check if the doctor ID already exists for the given admin ID
        cursor.execute(
            """
            SELECT * FROM doctor WHERE doctor_id = %s AND id = %s
            """,
            (doctor_id, admin_id)
        )
        existing_doctor = cursor.fetchone()

        if existing_doctor:
            return jsonify(success=False, message="Doctor with this ID already exists for the specified admin.")

        # Insert the new doctor with the associated admin ID
        cursor.execute(
            """
            INSERT INTO doctor (doctor_id, name, email, password, id) 
            VALUES (%s, %s, %s, %s, %s)
            """,
            (doctor_id, name, email, password, admin_id)
        )
        connection.commit()
        
        # Set up the email
        subject = "Credentials for Diabetic Retinopathy Section"
        body = f"Hello Doctor,\n\nYour credentials are as follows for login page for Diabetic Retinopathy Section\n\n\nYour Unique ID: {doctor_id}\n\nYour username for login is {email}\nPassword is {password}\n\nRegards,\nHospital Admin"

        # Create the email message
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))

        # Connect to the SMTP server
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.sendmail(SENDER_EMAIL, email, msg.as_string())
        server.quit()
        return jsonify(success=True)
    except Exception as e:
        print(f"Error: {e}")
        return jsonify(success=False, message="Check the issue.")
    finally:
        cursor.close()
        connection.close()

# Get doctors route
@app.route('/get-doctors', methods=['GET'])
def get_doctors():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Ensure the admin is logged in
    if 'admin_logged_in' not in session:
        return redirect(url_for('admin_login'))

    # Get the logged-in admin's ID
    admin_id = session.get('admin_id')

    try:
        # Fetch doctors linked to the logged-in admin
        cursor.execute(
            """
            SELECT doctor_id, name, email 
            FROM doctor 
            WHERE id = %s
            ORDER BY doctor_id ASC
            """,
            (admin_id,)
        )
        doctors = cursor.fetchall()
        return jsonify(doctors)
    except Exception as e:
        print(f"Error: {e}")
        return jsonify(success=False, message="Failed to fetch doctors.")
    finally:
        cursor.close()
        connection.close()

@app.route('/delete-doctor', methods=['POST'])
def delete_doctor():
    try:
        # Get JSON data from the request
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'Invalid or missing JSON payload.'}), 400

        #admin_id = data.get('adminId')
        # Get the logged-in admin's ID
        admin_id = session.get('admin_id')
        doctor_id = data.get('doctorId')

        if not admin_id or not doctor_id:
            return jsonify({'success': False, 'message': 'Admin ID and Doctor ID are required.'}), 400

        print(f"Received request to delete doctor with ID: {doctor_id} by Admin ID: {admin_id}")

        # Connect to the database
        connection = get_db_connection()
        cursor = connection.cursor()

        # Verify if the admin ID exists (optional: for additional security)
        cursor.execute("SELECT * FROM admin WHERE id = %s", (admin_id,))
        admin = cursor.fetchone()
        if not admin:
            return jsonify({'success': False, 'message': 'Invalid Admin ID!'}), 404

        # Delete the doctor from the database
        delete_query = "DELETE FROM doctor WHERE doctor_id = %s"
        cursor.execute(delete_query, (doctor_id,))
        connection.commit()

        # Check if a row was deleted
        if cursor.rowcount == 0:
            return jsonify({'success': False, 'message': 'Doctor ID not found!'}), 404

        return jsonify({'success': True, 'message': 'Doctor deleted successfully!'}), 200

    except mysql.connector.Error as err:
        print(f"Database error: {err}")
        return jsonify({'success': False, 'message': f"Database error: {err}"}), 500
    except Exception as e:
        print(f"Unexpected error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        # Close the connection
        if 'cursor' in locals() and cursor:
            cursor.close()
        if 'connection' in locals() and connection:
            connection.close()


            
@app.route('/patient_details')
def patient_details():
    # Auto-generate patient ID and pass it to the form
    auto_generated_id = get_next_patient_id()
    return render_template('patient_details.html', patient_id=auto_generated_id, class_name=session['class_name'])

@app.route('/search_patient', methods=['POST'])
def search_patient():
    # Retrieve the patient ID from the form submission
    patient_id = request.form.get('patient_id')
    email=session['email']
    
    if not patient_id:
        return render_template('popup.html', message="No Patient ID provided!")

    # Connect to the database and fetch patient details
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)  # Use dictionary=True for fetching results as dictionaries
    try:
        cursor.execute("SELECT * FROM student WHERE patient_id = %s and email=%s", (patient_id,email))
        patient = cursor.fetchone()  # Fetch the single matching record
        
        if patient:
            return render_template('patient_details_display.html', patient=patient)  # Pass patient details to the template
        else:
            return render_template('popup.html', message=f"No patient found with ID: {patient_id}")
    except Error as e:
        return render_template('popup.html', message=f"Database error: {e}")
    finally:
        cursor.close()
        connection.close()

@app.route('/submit', methods=['POST'])
def submit():
    patient_id = request.form['patient_id']
    name = request.form['name']
    session['pname'] = name
    gender = request.form['gender']
    dob = request.form['dob']
    age = request.form['age']
    contact_info = request.form['contact_info']
    test_date = request.form['test_date']
    test_type = request.form['test_type']
    doctor = request.form['doctor']
    result = request.form['result']
    action = request.form['action']
    schedule = request.form['schedule']
    session['test_date'] = schedule
    email = session['email']

    # Check if patient_id already exists in the database
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM student WHERE patient_id = %s", (patient_id,))
    count = cursor.fetchone()[0]

    if count > 0:  # If patient_id already exists
        cursor.close()
        connection.close()
        return render_template('popup.html', message="Patient ID already exists. Please use a different ID.")

    # Save data to the MySQL database if patient_id is unique
    try:
        cursor.execute(""" 
            INSERT INTO student (
                patient_id, name, gender, dob, age, contact_info, 
                test_date, test_type, doctor, result, action, schedule, email
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (patient_id, name, gender, dob, age, contact_info, test_date, test_type, doctor, result, action, schedule, email))
        connection.commit()
        cursor.close()
        connection.close()

        # Send SMS Notification
        phone_number = "+91" + contact_info  # Assuming contact_info contains the phone number
        message_body = (
            f"Hello {name},\n\n"
            f"This is a notification regarding your recent diabetic retinopathy test (Patient ID: {patient_id}) conducted on {test_date}.\n\n"
            f"**Test Result:** {result}\n\n"
            f"Please consult your healthcare provider to discuss the next steps and any necessary treatments.\n\n"
            f"Thank you for choosing our services.\n\n"
            f"Best regards,\n"
            f"Anu's Eye Care"
        )

        try:
            message = client.messages.create(
                body=message_body,
                from_=TWILIO_PHONE_NUMBER,
                to=phone_number
            )
            return render_template('popup.html', message="Patient details submitted successfully! SMS sent.")

        except Exception as e:
            return render_template('popup.html', message=f"Patient details submitted, but SMS failed: {e}")

    except Error as e:
        cursor.close()
        connection.close()
        return render_template('popup.html', message=f"Error: {e}")


@app.route('/email')
def email_page():
    return render_template('email.html')


# Route to reset doctor password
@app.route('/reset-password', methods=['POST'])
def reset_password():
    try:
        data = request.get_json()
        #admin_id = data.get('adminId')
        # Get the logged-in admin's ID
        admin_id = session.get('admin_id')
        doctor_id = data.get('doctorId')
        new_password = data.get('newPassword')


        print(admin_id)
        print(doctor_id)
        print(new_password)

        # Validate input fields
        if not admin_id or not doctor_id or not new_password:
            return jsonify({"success": False, "message": "All fields are required!"}), 400

        # Connect to the database
        connection = get_db_connection()
        cursor=connection.cursor()
        #with connection.cursor() as cursor:
            # Verify if the admin exists
        cursor.execute("SELECT * FROM admin WHERE id = %s", (admin_id,))
        admin = cursor.fetchone()
        if not admin:
            return jsonify({"success": False, "message": "Admin not found!"}), 404

            # Verify if the doctor exists
        cursor.execute("SELECT * FROM doctor WHERE doctor_id = %s AND id = %s", (doctor_id, admin_id))

        doctor = cursor.fetchone()
        if not doctor:
                return jsonify({"success": False, "message": "Doctor not found!"}), 404

            # Update doctor's password
        cursor.execute("UPDATE doctor SET password = %s WHERE doctor_id = %s", (new_password, doctor_id))
        connection.commit()

        return jsonify({"success": True, "message": "Password reset successfully!"})
    except Exception as e:
        print(f"Error: {e}")
        return jsonify({"success": False, "message": "An error occurred while resetting the password."}), 500
    finally:
        connection.close()

@app.route('/')
def home():
    #pname=session['pname']
    #print(pname)
    return render_template('home.html')  

@app.route('/homey',methods=['GET'])
def homey():
   session.clear()
   return render_template('home.html')

@app.route('/faq')
def faq():
    # Renders the FAQ page
    return render_template('faq.html')


if __name__ == '__main__':
    app.run(debug=True, port=int(os.environ.get('PORT', 5000)))
