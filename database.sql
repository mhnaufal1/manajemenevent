-- Create Database
CREATE DATABASE IF NOT EXISTS ucm_event_system;
USE ucm_event_system;

-- Table: users
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    role ENUM('superadmin', 'admin', 'mahasiswa') NOT NULL,
    photo VARCHAR(255) DEFAULT 'default.png',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table: events
CREATE TABLE IF NOT EXISTS events (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    category VARCHAR(50) NOT NULL,
    date DATETIME NOT NULL,
    location VARCHAR(100) NOT NULL,
    quota INT NOT NULL,
    remaining_quota INT NOT NULL,
    poster VARCHAR(255),
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);

-- Table: registrations
CREATE TABLE IF NOT EXISTS registrations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    event_id INT NOT NULL,
    status ENUM('pending', 'approved', 'rejected', 'cancelled') DEFAULT 'pending',
    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE,
    UNIQUE KEY unique_registration (user_id, event_id)
);

-- Table: attendance
CREATE TABLE IF NOT EXISTS attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    registration_id INT NOT NULL,
    checkin_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (registration_id) REFERENCES registrations(id) ON DELETE CASCADE
);

-- Table: audit_logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    action VARCHAR(255) NOT NULL,
    table_name VARCHAR(50),
    details TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- View: Event Report with Creator
CREATE OR REPLACE VIEW view_event_details AS
SELECT 
    e.id AS event_id,
    e.title,
    e.date,
    e.category,
    e.quota,
    e.remaining_quota,
    u.name AS organizer_name,
    COUNT(r.id) AS total_registrants
FROM events e
LEFT JOIN users u ON e.created_by = u.id
LEFT JOIN registrations r ON e.id = r.event_id AND r.status != 'cancelled'
GROUP BY e.id;

-- Stored Procedure: Monthly Event Report
DELIMITER //
CREATE PROCEDURE laporan_event_bulanan(IN p_month INT, IN p_year INT)
BEGIN
    SELECT 
        e.title,
        e.date,
        COUNT(r.id) as total_participants,
        e.category
    FROM events e
    LEFT JOIN registrations r ON e.id = r.event_id
    WHERE MONTH(e.date) = p_month AND YEAR(e.date) = p_year
    GROUP BY e.id;
END //
DELIMITER ;

-- Stored Procedure: User Statistics per Month
DELIMITER //
CREATE PROCEDURE statistik_user_bulanan()
BEGIN
    SELECT 
        role,
        COUNT(*) as count,
        MONTH(created_at) as month
    FROM users
    WHERE created_at >= DATE_SUB(NOW(), INTERVAL 1 YEAR)
    GROUP BY role, MONTH(created_at);
END //
DELIMITER ;

-- Trigger: Decrease Quota on Approved Registration
DELIMITER //
CREATE TRIGGER after_registration_approve
AFTER UPDATE ON registrations
FOR EACH ROW
BEGIN
    IF NEW.status = 'approved' AND OLD.status != 'approved' THEN
        UPDATE events SET remaining_quota = remaining_quota - 1 WHERE id = NEW.event_id;
    END IF;
    IF NEW.status = 'cancelled' AND OLD.status = 'approved' THEN
         UPDATE events SET remaining_quota = remaining_quota + 1 WHERE id = NEW.event_id;
    END IF;
END //
DELIMITER ;

-- Trigger: Log Audit on Event Delete
DELIMITER //
CREATE TRIGGER before_event_delete
BEFORE DELETE ON events
FOR EACH ROW
BEGIN
    INSERT INTO audit_logs (user_id, action, table_name, details)
    VALUES (old.created_by, 'DELETE', 'events', CONCAT('Deleted event: ', OLD.title));
END //
DELIMITER ;

-- Insert Default Super Admin (password: admin123)
-- Hash: $2b$12$7k.... (This will be handled by application, inserting placeholder for now if needed, but app should handle init)
-- For now, we will create a python script to seed initial data safely.
