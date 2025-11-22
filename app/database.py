import sqlite3
import uuid
import os
from datetime import datetime
from typing import Dict, List, Tuple, Optional

class RecruitmentDatabase:
    def __init__(self, db_path: str = "app/database/recruitment.db"):
        self.db_path = db_path
        
        # Ensure the database directory exists and is writable
        db_dir = os.path.dirname(os.path.abspath(db_path))
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        
        # Check if database file exists, if not it will be created
        db_exists = os.path.exists(db_path)
        
        try:
            self.conn = sqlite3.connect(db_path, check_same_thread=False)
            # Enable write-ahead logging for better concurrent access
            self.conn.execute("PRAGMA journal_mode=WAL")
            
            if not db_exists:
                print(f"Creating new database at: {os.path.abspath(db_path)}")
            
            self.create_tables()
        except sqlite3.OperationalError as e:
            print(f"Database error: {e}")
            print(f"Database path: {os.path.abspath(db_path)}")
            print(f"Directory writable: {os.access(db_dir if db_dir else '.', os.W_OK)}")
            raise
    
    def create_tables(self):
        cursor = self.conn.cursor()
        
        # Threads table to store recruitment processes
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS recruitment_threads (
                thread_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                job_title TEXT,
                company_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Thread data table to store all process data
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS thread_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL,
                data_key TEXT NOT NULL,
                data_value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (thread_id) REFERENCES recruitment_threads(thread_id),
                UNIQUE(thread_id, data_key)
            )
        ''')
        
        self.conn.commit()
        print("Database tables created successfully")
    
    def generate_thread_id(self) -> str:
        """Generate a unique thread ID"""
        return str(uuid.uuid4())
    
    def create_thread(self, thread_id: str, title: str = "New Recruitment", 
                     job_title: str = "", company_name: str = "") -> bool:
        """Create a new recruitment thread"""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT INTO recruitment_threads (thread_id, title, job_title, company_name)
                VALUES (?, ?, ?, ?)
            ''', (thread_id, title, job_title, company_name))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
    
    def update_thread_title(self, thread_id: str, title: str):
        """Update the title of a thread"""
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE recruitment_threads 
            SET title = ?, updated_at = CURRENT_TIMESTAMP
            WHERE thread_id = ?
        ''', (title, thread_id))
        self.conn.commit()
    
    def update_thread_info(self, thread_id: str, job_title: str, company_name: str):
        """Update job title and company name"""
        cursor = self.conn.cursor()
        cursor.execute('''
            UPDATE recruitment_threads 
            SET job_title = ?, company_name = ?, updated_at = CURRENT_TIMESTAMP
            WHERE thread_id = ?
        ''', (job_title, company_name, thread_id))
        self.conn.commit()
    
    def get_all_threads(self) -> Dict[str, Dict]:
        """Retrieve all recruitment threads"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT thread_id, title, job_title, company_name, created_at, updated_at
            FROM recruitment_threads
            ORDER BY updated_at DESC
        ''')
        
        threads = {}
        for row in cursor.fetchall():
            thread_id, title, job_title, company_name, created_at, updated_at = row
            threads[thread_id] = {
                'title': title,
                'job_title': job_title,
                'company_name': company_name,
                'created_at': created_at,
                'updated_at': updated_at
            }
        
        return threads
    
    def get_thread(self, thread_id: str) -> Optional[Dict]:
        """Get a specific thread"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT thread_id, title, job_title, company_name, created_at, updated_at
            FROM recruitment_threads
            WHERE thread_id = ?
        ''', (thread_id,))
        
        row = cursor.fetchone()
        if row:
            thread_id, title, job_title, company_name, created_at, updated_at = row
            return {
                'thread_id': thread_id,
                'title': title,
                'job_title': job_title,
                'company_name': company_name,
                'created_at': created_at,
                'updated_at': updated_at
            }
        return None
    
    def save_thread_data(self, thread_id: str, data_key: str, data_value: str):
        """Save or update data for a thread"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO thread_data (thread_id, data_key, data_value)
            VALUES (?, ?, ?)
            ON CONFLICT(thread_id, data_key) 
            DO UPDATE SET data_value = ?, updated_at = CURRENT_TIMESTAMP
        ''', (thread_id, data_key, data_value, data_value))
        self.conn.commit()
    
    def get_thread_data(self, thread_id: str, data_key: str) -> Optional[str]:
        """Retrieve specific data for a thread"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT data_value FROM thread_data
            WHERE thread_id = ? AND data_key = ?
        ''', (thread_id, data_key))
        
        row = cursor.fetchone()
        return row[0] if row else None
    
    def get_all_thread_data(self, thread_id: str) -> Dict[str, str]:
        """Retrieve all data for a thread"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT data_key, data_value FROM thread_data
            WHERE thread_id = ?
        ''', (thread_id,))
        
        data = {}
        for row in cursor.fetchall():
            data_key, data_value = row
            data[data_key] = data_value
        
        return data
    
    def delete_thread(self, thread_id: str):
        """Delete a thread and all its data"""
        cursor = self.conn.cursor()
        cursor.execute('DELETE FROM thread_data WHERE thread_id = ?', (thread_id,))
        cursor.execute('DELETE FROM recruitment_threads WHERE thread_id = ?', (thread_id,))
        self.conn.commit()
    
    def close(self):
        """Close database connection"""
        self.conn.close()
    
    def reset_database(self):
        """Reset the entire database - USE WITH CAUTION"""
        cursor = self.conn.cursor()
        cursor.execute('DROP TABLE IF EXISTS thread_data')
        cursor.execute('DROP TABLE IF EXISTS recruitment_threads')
        self.conn.commit()
        self.create_tables()
        print("Database reset successfully")