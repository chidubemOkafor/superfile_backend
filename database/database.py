import sqlite3

connection = sqlite3.connect("database/superfile.db")

connection.execute("PRAGMA foreign_keys = ON;")
cursor = connection.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS User (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL UNIQUE,
    active_vault_url TEXT NOT NULL,
    phone TEXT NOT NULL,
    session TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS Vault (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vault_id TEXT NOT NULL UNIQUE,
    user_id TEXT NOT NULL,
    vault_url TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    access_hash TEXT NOT NULL,   
    title TEXT NOT NULL,     
    FOREIGN KEY (user_id) REFERENCES User(user_id) ON DELETE CASCADE
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS File (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id TEXT NOT NULL UNIQUE,
    key TEXT NOT NULL UNIQUE,
    metadata TEXT NOT NULL,
    vault_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    FOREIGN KEY (vault_id) REFERENCES Vault(vault_id) ON DELETE CASCADE
)
""")

connection.commit()
