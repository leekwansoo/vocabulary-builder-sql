import streamlit as st 
from utils.main_sql import DEFAULT_CATEGORIES
from utils.main_sql import DIFFICULTY_LEVELS
import json
import os
import sqlite3
import json
from utils.sql_manager import get_categories_from_db
from utils.sql_manager import create_table, add_word_to_db
from utils.main_sql import DEFAULT_VOCABULARY_FILE

db_names = ["level1_words.db", "level2_words.db", "level3_words.db"]
db1, db2, db3 = db_names
print(db1, db2, db3)
#categories = DEFAULT_CATEGORIES
categories = {cat.lower() for cat in DEFAULT_CATEGORIES}
# 🔧 Connect to a specific database
def connect(db_name):
    return sqlite3.connect(db_name)

# View words from a category in a specific database
def view_words_from_db(db_name, category):
    print(f"Viewing words from {db_name} in category {category}")
    conn = connect(db_name)
    cursor = conn.execute(f'SELECT * FROM {category}')
    for row in cursor.fetchall():
        print({
            "id": row[0],
            "data": json.loads(row[1])
        })
    conn.close()
    
# Streamlit Program for Data Entry UI
st.title("➕ Add New Word")

st.sidebar.markdown("📝 **Add New Word:**")
st.sidebar.subheader("Enter the details of the new word below:")
category = st.sidebar.radio("Word Category:", DEFAULT_CATEGORIES, key="word_category_radio", horizontal =True).lower()
difficulty_level = st.sidebar.radio("Difficulty Level:", DIFFICULTY_LEVELS, key="word_difficulty_select", horizontal=True)
db_name = st.sidebar.radio("Select Database Level:", db_names, index=0, key="db_level_select", horizontal=True)
# Upload File for media (optional)
media_file = st.sidebar.file_uploader("Upload Media File (optional):", type=["mp4", "jpg", "wav"])
if media_file:
    media_path = os.path.join("media", media_file.name)
    with open(media_path, "wb") as f:
        f.write(media_file.getbuffer())
    st.sidebar.success(f"Uploaded file saved to {media_path}")
media = f"media/{media_file.name}" if media_file else ""
print(media)

word = st.text_input("Word")
meaning = st.text_input("Meaning")
expressions = st.text_area("Expressions (one per line)", height=100).split("\n")
phrase = st.text_input("Example Phrase (optional)")

if st.button("➕ Add Word", key="add_word_button"):
    # Add the new word to the vocabulary
    word_entry = {
        "word": word,
        "meaning": meaning,
        "expressions": [expr.strip() for expr in expressions if expr.strip()],
        "phrase": phrase,
        "media": media,
        "category": category,
    }
    # Insert into DB and get the generated row id
    try:
        new_id = add_word_to_db(db_name, category, word_entry)
        # Attach id to entry so UI can use it for stable keys
        word_entry['id'] = new_id

        # Append to vocabulary file for persistence (include id)
        try:
            with open(DEFAULT_VOCABULARY_FILE, 'a', encoding='utf-8') as vf:
                vf.write(f"{word_entry['word']} | {word_entry['meaning']} | {word_entry['phrase']} | {word_entry['media']} | {word_entry['category']} | {word_entry['id']}\n")
        except Exception as e:
            st.warning(f"Could not append to {DEFAULT_VOCABULARY_FILE}: {e}")

        st.success(f"✅ Word '{word}' added to category '{category}' (id={new_id}).")
    except Exception as e:
        st.error(f"Failed to add word: {e}")
