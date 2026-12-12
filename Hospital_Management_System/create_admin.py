from werkzeug.security import generate_password_hash
import mysql.connector
from db_config import DB_CONFIG
conn=mysql.connector.connect(**DB_CONFIG)
cur=conn.cursor()
username,password="Admin","Admin"
cur.execute("SELECT id FROM admins WHERE username=%s",(username,))
if cur.fetchone():
    cur.execute("UPDATE admins SET password_hash=%s,full_name=%s,status='Active' WHERE username=%s",(generate_password_hash(password),"Hospital Administrator",username))
else:
    cur.execute("INSERT INTO admins(username,password_hash,full_name) VALUES(%s,%s,%s)",(username,generate_password_hash(password),"Hospital Administrator"))
conn.commit(); cur.close(); conn.close()
print("Admin login created: Admin / Admin. Change credentials before deployment.")
