# Hospital Management System — Flask + MySQL

## WAMP / MySQL compatibility
The SQL schema is designed for MySQL 5.6.12 (InnoDB, ordinary indexes and foreign keys; no JSON fields or newer SQL syntax). WAMP's Apache 2.4.4 and PHP 5.4.12 do not run Flask. Start WAMP only for its MySQL service, and run Flask separately with Python.

## Installation
1. Start WAMP and confirm MySQL is running on port 3306.
2. Open phpMyAdmin and import `Hospital.sql`.
3. Edit `db_config.py` with your WAMP MySQL host, port, username and password.
4. Open Command Prompt in this folder:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   python create_admin.py
   python app.py
   ```
5. Browse to http://127.0.0.1:5000

Default login: **Admin** / **Admin**

## Modules
Admin dashboard, doctor records, patient records, departments, appointments, admissions/IPD, pharmacy medicine inventory, laboratory test catalogue, billing/payments, staff records and monthly revenue reports.

## Notes
This is a demonstration/academic starter project, not a production clinical system. Before real use, add CSRF protection, role-based permissions, audit logs, secure password change/reset, backups, HTTPS, stronger validation and applicable healthcare privacy safeguards. Change `app.secret_key` in `app.py` and replace the default admin password.
