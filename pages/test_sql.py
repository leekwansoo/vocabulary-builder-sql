"""
Main utility functions for vocabulary builder applications
Contains reusable functions that can be used across different apps
"""
import streamlit as st 
import sqlite3
import io
import tempfile
import os
import json
from utils.main_sql import DEFAULT_CATEGORIES, DB_NAMES

db1, db2, db3 = DB_NAMES

st.title("Test SQL Database Connection and Data Retrieval")
st.sidebar.title("Database Test Sidebar")
selected_level = st.sidebar.radio("Select Database Level", options=["Level 1", "Level 2", "Level 3"])

if selected_level == "Level 1":
    db_file = db1
elif selected_level == "Level 2":
    db_file = db2
else:
    db_file = db3
    
def load_word_pools_from_db(db_file):
    """
    Load word pools from a level-specific SQL database
    
    Args:
        level (int): Difficulty level (1, 2, or 3)
        
    Returns:
        dict: Dictionary containing word pools for each category
    """
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    
    word_pools = {}
    for category in DEFAULT_CATEGORIES:
        try:
            cursor.execute(f"SELECT word, meaning, phrase, expressions, media FROM {category}")
            rows = cursor.fetchall()
            word_pools[category] = []
            for row in rows:
                word_entry = {
                    "word": row[0],
                    "meaning": row[1],
                    "phrase": row[2],
                    "expressions": json.loads(row[3]) if row[3] else [],
                    "media": row[4]
                }
                word_pools[category].append(word_entry)
        except sqlite3.OperationalError:
            print(f"Warning: Table '{category}' does not exist in {db_file}")
            continue

    conn.close()
    return word_pools

word_pools = load_word_pools_from_db(db_file)
st.write(word_pools)