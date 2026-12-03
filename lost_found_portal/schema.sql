-- Lost and Found Portal - Database Schema
-- Run with:  mysql -u root -p < schema.sql

CREATE DATABASE IF NOT EXISTS lost_found_portal
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE lost_found_portal;

-- ------------------------------------------------------------------
-- 1. USER TABLE
-- ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  user_id     INT AUTO_INCREMENT PRIMARY KEY,
  name        VARCHAR(100) NOT NULL,
  email       VARCHAR(150) NOT NULL UNIQUE,
  password    VARCHAR(255) NOT NULL,
  phone       VARCHAR(15),
  address     VARCHAR(255),
  status      VARCHAR(20) DEFAULT 'Active',
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ------------------------------------------------------------------
-- 2. ADMIN TABLE
-- ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admin (
  admin_id    INT AUTO_INCREMENT PRIMARY KEY,
  name        VARCHAR(100) NOT NULL,
  email       VARCHAR(150) NOT NULL UNIQUE,
  password    VARCHAR(255) NOT NULL
);

-- ------------------------------------------------------------------
-- 3. LOST ITEM TABLE
-- ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS lost_items (
  lost_id           INT AUTO_INCREMENT PRIMARY KEY,
  user_id           INT NOT NULL,
  item_name         VARCHAR(100) NOT NULL,
  category          VARCHAR(50) NOT NULL,
  description       TEXT NOT NULL,
  location          VARCHAR(150) NOT NULL,
  lost_date         DATE NOT NULL,
  image_path        VARCHAR(255) DEFAULT NULL,
  status            VARCHAR(20) DEFAULT 'Lost',   -- Lost / Matched / Returned
  matched_found_id  INT DEFAULT NULL,
  created_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- ------------------------------------------------------------------
-- 4. FOUND ITEM TABLE
-- ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS found_items (
  found_id        INT AUTO_INCREMENT PRIMARY KEY,
  user_id         INT NOT NULL,
  item_name       VARCHAR(100) NOT NULL,
  category        VARCHAR(50) NOT NULL,
  description     TEXT NOT NULL,
  location        VARCHAR(150) NOT NULL,
  found_date      DATE NOT NULL,
  image_path      VARCHAR(255) DEFAULT NULL,
  status          VARCHAR(20) DEFAULT 'Found',   -- Found / Matched / Returned
  matched_lost_id INT DEFAULT NULL,
  created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

ALTER TABLE lost_items
  ADD CONSTRAINT fk_lost_matched_found
  FOREIGN KEY (matched_found_id) REFERENCES found_items(found_id) ON DELETE SET NULL;

ALTER TABLE found_items
  ADD CONSTRAINT fk_found_matched_lost
  FOREIGN KEY (matched_lost_id) REFERENCES lost_items(lost_id) ON DELETE SET NULL;

-- ------------------------------------------------------------------
-- 5. CHAT TABLE
-- ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chats (
  chat_id      INT AUTO_INCREMENT PRIMARY KEY,
  sender_id    INT NOT NULL,
  receiver_id  INT NOT NULL,
  lost_id      INT NOT NULL,
  found_id     INT NOT NULL,
  message      TEXT NOT NULL,
  sent_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (sender_id)   REFERENCES users(user_id)      ON DELETE CASCADE,
  FOREIGN KEY (receiver_id) REFERENCES users(user_id)      ON DELETE CASCADE,
  FOREIGN KEY (lost_id)     REFERENCES lost_items(lost_id)  ON DELETE CASCADE,
  FOREIGN KEY (found_id)    REFERENCES found_items(found_id) ON DELETE CASCADE
);

-- ------------------------------------------------------------------
-- 6. COMPLAINT TABLE
-- ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS complaints (
  complaint_id  INT AUTO_INCREMENT PRIMARY KEY,
  user_id       INT NOT NULL,
  lost_id       INT DEFAULT NULL,
  found_id      INT DEFAULT NULL,
  description   TEXT NOT NULL,
  status        VARCHAR(20) DEFAULT 'Pending',  -- Pending / Resolved
  created_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id)  REFERENCES users(user_id)       ON DELETE CASCADE,
  FOREIGN KEY (lost_id)  REFERENCES lost_items(lost_id)  ON DELETE CASCADE,
  FOREIGN KEY (found_id) REFERENCES found_items(found_id) ON DELETE CASCADE
);

-- ------------------------------------------------------------------
-- 7. REVIEW TABLE
-- ------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reviews (
  review_id    INT AUTO_INCREMENT PRIMARY KEY,
  reviewer_id  INT NOT NULL,
  lost_id      INT DEFAULT NULL,
  found_id     INT DEFAULT NULL,
  rating       TINYINT NOT NULL,   -- 1-5
  comment      TEXT,
  created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (reviewer_id) REFERENCES users(user_id)       ON DELETE CASCADE,
  FOREIGN KEY (lost_id)     REFERENCES lost_items(lost_id)  ON DELETE CASCADE,
  FOREIGN KEY (found_id)    REFERENCES found_items(found_id) ON DELETE CASCADE
);

-- Helpful indexes for search / matching queries
CREATE INDEX idx_lost_category   ON lost_items(category);
CREATE INDEX idx_found_category  ON found_items(category);
CREATE INDEX idx_lost_status     ON lost_items(status);
CREATE INDEX idx_found_status    ON found_items(status);
