import streamlit as st 
import sqlite3
import json
import os
from utils.sql_manager import delete_word_by_id

# Get values for databases and categories
from utils.sql_manager import get_categories_from_db, view_words_from_db, DB_NAMES, category_list
db1, db2, db3 = DB_NAMES
category_list = category_list

# 🔧 Connect to a specific database

st.title("📖 View Words from SQL Database")   
# Choose your level
db_choice = st.sidebar.radio("Select Database Level:", DB_NAMES, index=0)
category = st.sidebar.radio("Select Category to View Words:", category_list)
categories = get_categories_from_db(db_choice)
if categories:
    st.sidebar.write(f"Available Categories in {db_choice}: {categories}")
else:
    st.sidebar.write(f"No categories found in {db_choice}.")
    
input = st.sidebar.text_input("Search word", ).lower()
if input:
    st.write(f"### Search Results for '{input}' in database '{db_choice}':")
    categories = get_categories_from_db(db_choice)
    for category in categories:
        print(db_choice, category)
        # st.write(f"### Search Results for '{input}' in '{category}' of database '{db_choice}':")
        words = view_words_from_db(db_choice, category)
        filtered_words = [word for word in words if input.lower() in word['word'].lower()]
        print(f"Filtered words: {filtered_words}")
        if filtered_words:
            for word in filtered_words:
                st.write(word)
                if st.button("Delete", key=f"delete_{word['id']}", help="Delete this word from vocabulary"):
                    deleted = delete_word_by_id(db_choice, category, word['id'])
                    if deleted:
                        st.success(f"Word with ID {word['id']} deleted from category '{category}' in database '{db_choice}'.")
                    else:
                        st.error(f"Word with ID {word['id']} not found in category '{category}' in database '{db_choice}'.")
                
            

if st.button("View Words"):
    st.write(f"### Viewing words from '{category}' in database '{db_choice}':")

    # View words
    words = view_words_from_db(db_choice, category)
    filtered_words = [word for word in words if input.lower() in word['word'].lower()]
       
    if filtered_words:
        for word in filtered_words:
            st.write(word)
            if st.button("Delete", key=f"delete_{word['id']}", help="Delete this word from vocabulary"):
                deleted = delete_word_by_id(db_choice, category, word['id'])
                if deleted:
                    st.success(f"Word with ID {word['id']} deleted from category '{category}' in database '{db_choice}'.")
                else:
                    st.error(f"Word with ID {word['id']} not found in category '{category}' in database '{db_choice}'.")
    else:
        st.error(f"Words not found in category '{category}' in database '{db_choice}'.")

