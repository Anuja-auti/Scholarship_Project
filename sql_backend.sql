
CREATE DATABASE scholarship_db;
USE scholarship_db;

-- USERS TABLE
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(100) UNIQUE,
    password VARCHAR(100),
    password_hash VARCHAR(255)
);

-- PASSWORD RESET TOKENS
CREATE TABLE password_reset_tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- STUDENT PROFILE
CREATE TABLE profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    full_name VARCHAR(100),
    email VARCHAR(100),
    course VARCHAR(100),
    category VARCHAR(50),
    current_year VARCHAR(50),
    cgpa FLOAT,
    gender VARCHAR(50),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- SCHOLARSHIPS
CREATE TABLE scholarships (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150),
    min_cgpa FLOAT,
    max_income INT,
    category VARCHAR(50),
    course VARCHAR(100)
);

INSERT INTO scholarships
(name, min_cgpa, max_income, category, course)
VALUES

('Merit Excellence Scholarship',
 8.0,
 800000,
 'General',
 'B.Tech'),

('SC/ST Education Support',
 6.5,
 600000,
 'SC/ST',
 'B.Tech'),

('OBC Higher Studies Grant',
 7.0,
 700000,
 'OBC',
 'B.Tech'),

('Women in Technology Scholarship',
 7.5,
 900000,
 'General',
 'B.Tech'),

('Minority Student Aid',
 6.0,
 500000,
 'Minority',
 'B.Sc'),

('EWS Academic Assistance',
 6.5,
 400000,
 'EWS',
 'B.Sc'),

('Post Graduate Merit Scheme',
 8.2,
 1000000,
 'General',
 'M.Tech'),

('Girls Higher Education Support',
 7.0,
 600000,
 'General',
 'B.Sc');