"""
Database Migration Script - Admin Role Expansion
Adds new tables and columns without losing existing data.
Run: python migrate_db.py
"""
import mysql.connector
import os
from dotenv import load_dotenv

load_dotenv()

def migrate():
    print("Starting database migration...")
    try:
        cnx = mysql.connector.connect(
            user=os.environ.get('DB_USER', 'root'),
            password=os.environ.get('DB_PASSWORD', ''),
            host=os.environ.get('DB_HOST', 'localhost'),
            database=os.environ.get('DB_NAME', 'ucm_event_system')
        )
        cursor = cnx.cursor()

        migrations = [
            # 1. Add status and end_date to events table
            """ALTER TABLE events ADD COLUMN IF NOT EXISTS status 
               ENUM('draft','published','cancelled') DEFAULT 'published' AFTER poster""",
            """ALTER TABLE events ADD COLUMN IF NOT EXISTS end_date 
               DATETIME NULL AFTER date""",

            # 2. Event Categories table
            """CREATE TABLE IF NOT EXISTS event_categories (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL UNIQUE,
                description TEXT,
                color VARCHAR(20) DEFAULT '#B22222',
                created_by INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
            )""",

            # 3. Event Documentation table (gallery)
            """CREATE TABLE IF NOT EXISTS event_documentation (
                id INT AUTO_INCREMENT PRIMARY KEY,
                event_id INT NOT NULL,
                filename VARCHAR(255) NOT NULL,
                caption VARCHAR(255),
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
            )""",

            # 4. Notifications table
            """CREATE TABLE IF NOT EXISTS notifications (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                title VARCHAR(200) NOT NULL,
                message TEXT,
                is_read BOOLEAN DEFAULT FALSE,
                link VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )""",

            # 5. Insert default categories
            """INSERT IGNORE INTO event_categories (name, description, color) VALUES 
               ('Seminar', 'Kegiatan seminar dan talkshow', '#B22222'),
               ('Workshop', 'Pelatihan dan workshop praktis', '#1976D2'),
               ('Competition', 'Lomba dan kompetisi', '#388E3C'),
               ('Social', 'Kegiatan sosial dan volunteering', '#F57C00')""",
        ]

        for i, sql in enumerate(migrations, 1):
            try:
                cursor.execute(sql)
                cnx.commit()
                print(f"  [{i}/{len(migrations)}] OK")
            except mysql.connector.Error as err:
                # Skip if column/table already exists
                if err.errno in (1060, 1061, 1050):  # Duplicate column/key/table
                    print(f"  [{i}/{len(migrations)}] Skipped (already exists)")
                else:
                    print(f"  [{i}/{len(migrations)}] Warning: {err.msg}")

        cursor.close()
        cnx.close()
        print("Migration completed successfully!")

    except mysql.connector.Error as err:
        print(f"Migration failed: {err}")

if __name__ == '__main__':
    migrate()
