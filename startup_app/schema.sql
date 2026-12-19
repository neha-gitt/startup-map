CREATE DATABASE IF NOT EXISTS startup_map CHARACTER SET utf8mb4;
USE startup_map;

CREATE TABLE users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('user', 'startup', 'admin') NOT NULL DEFAULT 'user',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE startups (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    name              VARCHAR(150) NOT NULL,
    sector            VARCHAR(50),
    founded_year      SMALLINT,
    location          VARCHAR(80),
    funding_stage     VARCHAR(30),
    funding_amount_cr DECIMAL(8,2) DEFAULT 0,
    website           VARCHAR(255),
    latitude          DECIMAL(9,6),
    longitude         DECIMAL(9,6),
    owner_id          INT NULL,
    status            ENUM('verified', 'pending') NOT NULL DEFAULT 'verified',
    is_hiring         BOOLEAN NOT NULL DEFAULT 0,
    hiring_roles      VARCHAR(255),
    FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_sector (sector),
    INDEX idx_location (location),
    INDEX idx_stage (funding_stage)
);

CREATE TABLE favorites (
    user_id    INT NOT NULL,
    startup_id INT NOT NULL,
    PRIMARY KEY (user_id, startup_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (startup_id) REFERENCES startups(id) ON DELETE CASCADE
);

CREATE TABLE claims (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    startup_id INT NOT NULL,
    user_id    INT NOT NULL,
    status     ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (startup_id) REFERENCES startups(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
