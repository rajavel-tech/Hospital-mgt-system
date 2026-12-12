from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from db_config import DB_CONFIG
from mysql.connector import Error
from functools import wraps
from datetime import date, datetime
from decimal import Decimal



app = Flask(__name__)
app.secret_key = "CHANGE_THIS_SECRET_KEY_BEFORE_DEPLOYMENT"

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

def query(sql, params=(), one=False, commit=False):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        if commit:
            conn.commit()
            return cur.lastrowid
        return cur.fetchone() if one else cur.fetchall()
    finally:
        cur.close()
        conn.close()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def inject_globals():
    return {"today": date.today(), "admin_name": session.get("admin_name", "Administrator")}

@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        try:
            admin = query("SELECT * FROM admins WHERE username=%s AND status='Active'", (username,), one=True)
            if admin and check_password_hash(admin["password_hash"], password):
                session["admin_id"] = admin["id"]
                session["admin_name"] = admin["full_name"]
                flash("Welcome back. You are now signed in.", "success")
                return redirect(url_for("dashboard"))
            flash("Invalid username or password.", "danger")
        except Error as e:
            flash("Database connection failed. Check db_config.py settings and import Hospital.sql.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    stats = {
        "patients": query("SELECT COUNT(*) n FROM patients", one=True)["n"],
        "doctors": query("SELECT COUNT(*) n FROM doctors WHERE status='Active'", one=True)["n"],
        "appointments": query("SELECT COUNT(*) n FROM appointments WHERE appointment_date=CURDATE()", one=True)["n"],
        "admitted": query("SELECT COUNT(*) n FROM admissions WHERE status='Admitted'", one=True)["n"],
        "revenue": query("SELECT IFNULL(SUM(amount),0) n FROM payments WHERE DATE(payment_date)=CURDATE()", one=True)["n"],
        "pending": query("SELECT COUNT(*) n FROM bills WHERE payment_status<>'Paid'", one=True)["n"]
    }
    recent = query("""SELECT a.id,a.appointment_date,a.appointment_time,a.status,
                      p.full_name patient_name,d.full_name doctor_name
                      FROM appointments a JOIN patients p ON p.id=a.patient_id
                      JOIN doctors d ON d.id=a.doctor_id
                      ORDER BY a.appointment_date DESC,a.id DESC LIMIT 7""")
    return render_template("dashboard.html", stats=stats, recent=recent)

MODULES = {
 "doctors": ("Doctor Management", "doctors", ["full_name","specialization","qualification","phone","email","consultation_fee","status"]),
 "patients": ("Patient Management", "patients", ["full_name","gender","date_of_birth","phone","email","blood_group","address"]),
 "departments": ("Department Management", "departments", ["department_name","description","status"]),
 "staff": ("Staff Management", "staff", ["full_name","designation","department","phone","email","salary","status"]),
 "medicines": ("Pharmacy / Medicines", "medicines", ["medicine_name","category","batch_no","quantity","unit_price","expiry_date","supplier_name"]),
 "lab_tests": ("Laboratory Tests", "lab_tests", ["test_name","category","price","description","status"])
}
FIELD_LABELS = {
 "full_name":"Full Name","specialization":"Specialization","qualification":"Qualification","phone":"Phone",
 "email":"Email","consultation_fee":"Consultation Fee","status":"Status","gender":"Gender",
 "date_of_birth":"Date of Birth","blood_group":"Blood Group","address":"Address","department_name":"Department Name",
 "description":"Description","designation":"Designation","department":"Department","salary":"Salary",
 "medicine_name":"Medicine Name","category":"Category","batch_no":"Batch Number","quantity":"Quantity",
 "unit_price":"Unit Price","expiry_date":"Expiry Date","supplier_name":"Supplier Name","test_name":"Test Name","price":"Price"
}
DATE_FIELDS={"date_of_birth","expiry_date"}
NUMBER_FIELDS={"consultation_fee","salary","quantity","unit_price","price"}

def clean_value(field, value):
    value=value.strip()
    if value == "": return None
    if field in NUMBER_FIELDS:
        try: return float(value)
        except ValueError: return None
    return value

@app.route("/manage/<module>", methods=["GET","POST"])
@login_required
def manage(module):
    if module not in MODULES: return redirect(url_for("dashboard"))
    title, table, fields=MODULES[module]
    if request.method=="POST":
        vals=[clean_value(f,request.form.get(f,"")) for f in fields]
        placeholders=",".join(["%s"]*len(fields))
        sql="INSERT INTO %s (%s) VALUES (%s)"%(table,",".join(fields),placeholders)
        try:
            query(sql,tuple(vals),commit=True)
            flash(title+" record added successfully.","success")
        except Error as e:
            flash("Could not save record: "+str(e),"danger")
        return redirect(url_for("manage",module=module))
    rows=query("SELECT * FROM %s ORDER BY id DESC LIMIT 250"%table)
    return render_template("manage.html",module=module,title=title,fields=fields,labels=FIELD_LABELS,dates=DATE_FIELDS,numbers=NUMBER_FIELDS,rows=rows)

@app.route("/manage/<module>/delete/<int:record_id>", methods=["POST"])
@login_required
def delete_record(module,record_id):
    if module not in MODULES: return redirect(url_for("dashboard"))
    table=MODULES[module][1]
    try:
        query("DELETE FROM %s WHERE id=%%s"%table,(record_id,),commit=True)
        flash("Record deleted.","success")
    except Error:
        flash("This record cannot be deleted because it is linked to other records.","warning")
    return redirect(url_for("manage",module=module))

@app.route("/appointments", methods=["GET","POST"])
@login_required
def appointments():
    if request.method=="POST":
        try:
            query("""INSERT INTO appointments(patient_id,doctor_id,appointment_date,appointment_time,
                      reason,status) VALUES(%s,%s,%s,%s,%s,'Scheduled')""",
                  (request.form["patient_id"],request.form["doctor_id"],request.form["appointment_date"],
                   request.form["appointment_time"],request.form.get("reason","")),commit=True)
            flash("Appointment booked successfully.","success")
        except Error as e: flash("Unable to book appointment: "+str(e),"danger")
        return redirect(url_for("appointments"))
    patients=query("SELECT id,full_name FROM patients ORDER BY full_name")
    doctors=query("SELECT id,full_name,specialization FROM doctors WHERE status='Active' ORDER BY full_name")
    rows=query("""SELECT a.*,p.full_name patient_name,d.full_name doctor_name FROM appointments a
                  JOIN patients p ON p.id=a.patient_id JOIN doctors d ON d.id=a.doctor_id
                  ORDER BY a.appointment_date DESC,a.id DESC LIMIT 250""")
    return render_template("appointments.html",patients=patients,doctors=doctors,rows=rows)

@app.route("/appointments/status/<int:record_id>", methods=["POST"])
@login_required
def appointment_status(record_id):
    status=request.form.get("status","Scheduled")
    if status in ("Scheduled","Completed","Cancelled","No Show"):
        query("UPDATE appointments SET status=%s WHERE id=%s",(status,record_id),commit=True)
    return redirect(url_for("appointments"))

@app.route("/admissions", methods=["GET","POST"])
@login_required
def admissions():
    if request.method=="POST":
        query("""INSERT INTO admissions(patient_id,room_no,bed_no,admission_date,diagnosis,status)
                 VALUES(%s,%s,%s,%s,%s,'Admitted')""",
              (request.form["patient_id"],request.form.get("room_no"),request.form.get("bed_no"),
               request.form["admission_date"],request.form.get("diagnosis")),commit=True)
        flash("Patient admission recorded.","success")
        return redirect(url_for("admissions"))
    patients=query("SELECT id,full_name FROM patients ORDER BY full_name")
    rows=query("""SELECT a.*,p.full_name patient_name FROM admissions a JOIN patients p ON p.id=a.patient_id
                  ORDER BY a.id DESC LIMIT 250""")
    return render_template("admissions.html",patients=patients,rows=rows)

@app.route("/admissions/discharge/<int:record_id>",methods=["POST"])
@login_required
def discharge(record_id):
    query("UPDATE admissions SET status='Discharged',discharge_date=CURDATE() WHERE id=%s",(record_id,),commit=True)
    flash("Patient discharged.","success")
    return redirect(url_for("admissions"))

@app.route("/billing",methods=["GET","POST"])
@login_required
def billing():
    if request.method=="POST":
        bill_id=query("""INSERT INTO bills(patient_id,bill_date,description,amount,payment_status)
                         VALUES(%s,CURDATE(),%s,%s,'Pending')""",
                      (request.form["patient_id"],request.form["description"],request.form["amount"]),commit=True)
        flash("Bill #"+str(bill_id)+" created.","success")
        return redirect(url_for("billing"))
    patients=query("SELECT id,full_name FROM patients ORDER BY full_name")
    rows=query("""SELECT b.*,p.full_name patient_name FROM bills b JOIN patients p ON p.id=b.patient_id
                  ORDER BY b.id DESC LIMIT 250""")
    return render_template("billing.html",patients=patients,rows=rows)

@app.route("/billing/pay/<int:bill_id>",methods=["POST"])
@login_required
def pay_bill(bill_id):
    bill=query("SELECT * FROM bills WHERE id=%s",(bill_id,),one=True)
    if bill and bill["payment_status"]!="Paid":
        query("INSERT INTO payments(bill_id,amount,payment_mode) VALUES(%s,%s,%s)",
              (bill_id,bill["amount"],request.form.get("payment_mode","Cash")),commit=True)
        query("UPDATE bills SET payment_status='Paid' WHERE id=%s",(bill_id,),commit=True)
        flash("Payment recorded.","success")
    return redirect(url_for("billing"))

@app.route("/reports")

@login_required
def reports():
    monthly=query("""SELECT DATE_FORMAT(payment_date,'%Y-%m') month, SUM(amount) revenue
                     FROM payments GROUP BY DATE_FORMAT(payment_date,'%Y-%m')
                     ORDER BY month DESC LIMIT 12""")
    return render_template("reports.html",monthly=monthly)

@app.route("/profile")

@login_required
def profile():
    return render_template("profile.html")

if __name__=="__main__":
    app.run(host="127.0.0.1",port=5000,debug=True)
