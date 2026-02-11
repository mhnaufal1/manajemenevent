import mysql.connector
from mysql.connector import errorcode
import os
from dotenv import load_dotenv
from flask_bcrypt import Bcrypt

load_dotenv()
bcrypt = Bcrypt()

def init_db():
    print("Initializing Database...")
    try:
        # Connect to MySQL Server (without selecting DB first to create it)
        cnx = mysql.connector.connect(
            user=os.environ.get('DB_USER', 'root'),
            password=os.environ.get('DB_PASSWORD', ''),
            host=os.environ.get('DB_HOST', 'localhost')
        )
        cursor = cnx.cursor()
        
        db_name = os.environ.get('DB_NAME', 'ucm_event_system')
        
        # Read database.sql
        try:
            with open('database.sql', 'r') as f:
                sql_script = f.read()
        except FileNotFoundError:
            print("Error: database.sql file not found!")
            return

        # Split SQL script by semicolon but handle delimiter (simple split might break procedures)
        # For simplicity in this script, we'll execute the simple statements.
        # However, stored procedures with DELIMITER are tricky to parse simply. 
        # Better approach: Use mysql command line tool if available, or a robust parser.
        # Fallback: We will instruct the user to import via CLI for complex procedures if this fails.
        # OR: We try to handle it by using cursor.execute(..., multi=True) which supports this.
        
        # NOTE: data definition queries are better run directly.
        # Let's execute the file content using multi=True
        
        commands = sql_script.split(';')
        
        # First, ensure DB exists
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")
        cursor.execute(f"USE {db_name}")
        
        # We need to handle the DELIMITER logic which mysql-connector doesn't parse natively like CLI client.
        # This is a common pitfall. The provided database.sql uses DELIMITER.
        # Strategy: We will strip the DELIMITER lines and try to pass the blocks.
        
        print("Note: Stored Procedures/Triggers with DELIMITER must be imported manually via MySQL Workbench or CLI if this script fails on them.")
        print(f"Command: mysql -u {os.environ.get('DB_USER')} -p {db_name} < database.sql")
        
        # Let's check if we can just create the tables and the default user here.
        
        # Create Tables (Manual execution of the CREATE TABLE parts for safety if full script fails)
        # ... logic to parse acts as a heavy task. 
        # Instead, we will rely on the user having run the SQL file or we run a system command.
        
        print("Executing database.sql via system command...")
        # Construct command
        user = os.environ.get('DB_USER', 'root')
        password = os.environ.get('DB_PASSWORD', '')
        host = os.environ.get('DB_HOST', 'localhost')
        
        cmd = f"mysql -h {host} -u {user}"
        if password:
            cmd += f" -p{password}"
        cmd += f" < \"database.sql\""
        
        code = os.system(cmd)
        
        if code != 0:
            print("System command failed. Please ensure 'mysql' is in your PATH.")
        else:
            print("Database structure imported successfully.")
            
            # Now insert default superadmin
            cnx.database = db_name
            
            # Check if superadmin exists
            cursor.execute("SELECT * FROM users WHERE email = 'superadmin@umc.ac.id'")
            if not cursor.fetchone():
                hashed_pw = bcrypt.generate_password_hash('admin123').decode('utf-8')
                cursor.execute(
                    "INSERT INTO users (name, email, password, role, is_active) VALUES (%s, %s, %s, %s, %s)",
                    ('Super Admin', 'superadmin@umc.ac.id', hashed_pw, 'superadmin', True)
                )
                cnx.commit()
                print("Default Super Admin created: superadmin@umc.ac.id / admin123")
            else:
                print("Super Admin already exists.")

        cursor.close()
        cnx.close()
        
    except mysql.connector.Error as err:
        print(f"Failed connecting to database: {err}")

if __name__ == "__main__":
    init_db()
