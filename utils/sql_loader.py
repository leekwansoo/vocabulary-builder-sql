# sql_loader.py
# Utility to load JSON word lists into SQLite databases
import json
import sqlite3
import os

# Define your categories
from utils.main_sql import DEFAULT_CATEGORIES
category_list = {cat.lower() for cat in DEFAULT_CATEGORIES}
db1, db2, db3 = ["db1.db", "db2.db", "db3.db"]

# 🔧 Connect to a specific database
def connect(db_name):
    return sqlite3.connect(db_name)

# 🏗️ Create table using existing connection (local version to avoid database lock)
def create_table_local(cursor, category):
    cursor.execute(f'''
        CREATE TABLE IF NOT EXISTS {category} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT,
            meaning TEXT,
            phrase TEXT,
            expressions TEXT,
            media TEXT
        )
    ''')

# 🔧 Add media column to existing tables if it doesn't exist
def add_media_column_if_missing(cursor, category):
    try:
        # Check if media column exists by trying to select it
        cursor.execute(f"SELECT media FROM {category} LIMIT 1")
    except sqlite3.OperationalError:
        # Column doesn't exist, add it
        cursor.execute(f"ALTER TABLE {category} ADD COLUMN media TEXT DEFAULT ''")
        print(f"✅ Added 'media' column to existing '{category}' table")

# Insert entries into the table
def insert_entries(cursor, category, entries):
    for entry in entries:
        word = entry.get("word", "")
        meaning = entry.get("meaning", "")
        phrase = entry.get("phrase", "")
        expressions = json.dumps(entry.get("expressions", []), ensure_ascii=False)
        media = entry.get("media", "")
        cursor.execute(f'''
            INSERT INTO {category} (word, meaning, phrase, expressions, media)
            VALUES (?, ?, ?, ?, ?)
        ''', (word, meaning, phrase, expressions, media))

# Process a single JSON file into its corresponding DB
def process_file(json_file, db_file):
    if not os.path.exists(json_file):
        print(f"❌ File not found: {json_file}")
        return

    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    conn = connect(db_file)
    cursor = conn.cursor()

    for category in category_list:
        if category in data:
            create_table_local(cursor, category)
            add_media_column_if_missing(cursor, category)
            insert_entries(cursor, category, data[category])
            print(f"✅ Loaded {len(data[category])} words into '{category}' table in {db_file}")

    conn.commit()
    conn.close()

# Run patch for all levels
def main():
    files = [
        ("level1.json", "level1_words.db"),
        ("level2.json", "level2_words.db"),
        ("level3.json", "level3_words.db")
    ]
    for json_file, db_file in files:
        print(f"\n📦 Processing {json_file} → {db_file}")
        process_file(json_file, db_file)

if __name__ == "__main__":
    main()