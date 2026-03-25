
PRAGMA foreign_keys = ON;

-- USERS TABLE
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE,
    password TEXT,
    password_hash TEXT
);

-- PASSWORD RESET TOKENS
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- STUDENT PROFILE
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    full_name TEXT,
    email TEXT,
    course TEXT,
    category TEXT,
    current_year TEXT,
    cgpa REAL,
    gender TEXT,
    family_income INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- SCHOLARSHIPS
CREATE TABLE IF NOT EXISTS scholarships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    provider TEXT,
    description TEXT,
    website TEXT,
    min_cgpa REAL,
    max_income INTEGER,
    category TEXT,
    course TEXT,
    gender TEXT DEFAULT 'Any',
    level TEXT DEFAULT 'Any'
);

INSERT INTO scholarships
(name, provider, description, website, min_cgpa, max_income, category, course, gender, level)
VALUES
('Central Sector Scheme of Scholarship (CSSS)',
 'Department of Higher Education, India',
 'National Scholarship Portal scheme for meritorious college/university students from low-income families.',
 'https://scholarships.gov.in/',
 7.0,
 800000,
 'Any',
 'Any',
 'Any',
 'UG'),

('INSPIRE Scholarship for Higher Education (SHE)',
 'DST, Government of India',
 'Supports top-performing science students pursuing basic and natural sciences.',
 'https://online-inspire.gov.in/',
 8.0,
 NULL,
 'Any',
 'B.Sc',
 'Any',
 'UG'),

('AICTE Pragati Scholarship for Girls',
 'AICTE',
 'Financial support for girls studying in AICTE-approved technical institutions.',
 'https://www.aicte-india.org/',
 6.5,
 800000,
 'Any',
 'Engineering/B.Tech',
 'Female',
 'UG'),

('AICTE Saksham Scholarship',
 'AICTE',
 'Scholarship for specially-abled students in technical education.',
 'https://www.aicte-india.org/',
 6.0,
 800000,
 'Any',
 'Engineering/B.Tech',
 'Any',
 'UG'),

('Post Matric Scholarship for SC Students',
 'Government of India',
 'Financial aid for SC students pursuing post-matric and higher education.',
 'https://scholarships.gov.in/',
 5.5,
 250000,
 'SC',
 'Any',
 'Any',
 'UG/PG'),

('Post Matric Scholarship for ST Students',
 'Government of India',
 'Supports ST students to continue higher and professional studies.',
 'https://scholarships.gov.in/',
 5.5,
 250000,
 'ST',
 'Any',
 'Any',
 'UG/PG'),

('Merit Cum Means Scholarship for Minority Students',
 'Ministry of Minority Affairs',
 'Supports professional and technical studies for minority community students.',
 'https://scholarships.gov.in/',
 6.5,
 250000,
 'Minority',
 'Any',
 'Any',
 'UG/PG'),

('Reliance Foundation Undergraduate Scholarship',
 'Reliance Foundation',
 'Merit-based scholarship for first-year undergraduate students in India.',
 'https://www.reliancefoundation.org/',
 7.5,
 1500000,
 'Any',
 'Any',
 'Any',
 'UG'),

('Aditya Birla Scholarship',
 'Aditya Birla Group',
 'Prestigious scholarship for high-performing students in top institutes.',
 'https://www.adityabirla.com/',
 8.5,
 NULL,
 'Any',
 'Engineering/B.Tech',
 'Any',
 'UG/PG'),

('Foundation For Excellence Scholarship',
 'Foundation For Excellence',
 'Need-based support for meritorious engineering and medical students.',
 'https://ffe.org/',
 7.0,
 300000,
 'Any',
 'Engineering/B.Tech',
 'Any',
 'UG');