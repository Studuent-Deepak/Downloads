import mysql.connector

conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="Pratham@1968",
    database="proxy_attendance",
    port = 3306
)

print("Connected Successfully")