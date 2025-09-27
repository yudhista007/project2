import mysql.connector

connection = mysql.connector.connect(
    host="localhost",
    user="root",
    password="123456789",
    database="amazon_india"
)

print("✅ Connected:", connection.is_connected())
connection.close()
