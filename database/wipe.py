
import sqlite3
import os

def reset_database():
    """Completely wipe and recreate the database"""
    try:
        # Option 1: Delete the entire database file (simplest)
        db_path = "database/superfile.db"
        """
        if os.path.exists(db_path):
            os.remove(db_path)
            print("Database file deleted")"""
        
        # Option 2: If you want to keep the file but drop all tables
        # Uncomment this section instead of the file deletion above
        
        connection = sqlite3.connect(db_path)
        cursor = connection.cursor()
        
        # Get all table names
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        # Drop all tables
        for table in tables:
            cursor.execute(f"DROP TABLE IF EXISTS {table[0]}")
            print(f"Dropped table: {table[0]}")
        
        connection.commit()
        connection.close()
        
        
    except Exception as e:
        print(f"Error during database reset: {e}")