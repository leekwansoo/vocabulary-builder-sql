import sqlite3
import streamlit as st 
import os
import logging
import re
import json
import random
random.seed(42)
import uuid
random_num = random.randint(1, 100)
from utils.main_sql import ( 
    DEFAULT_CATEGORIES,
    DEFAULT_VOCABULARY_FILE,
    DIFFICULTY_LEVELS,
    LEVEL_DESCRIPTIONS,
    SPEED_OPTIONS,
    SPEED_LABELS
)

from utils.sql_manager import (
    get_categories_from_db,
    add_word_to_db,
    update_word_in_db,
    delete_word_from_db,
    delete_word_by_id,
)
from utils.main_sql import (
    load_word_pools_from_db, 
    create_audio_file, 
    load_vocabulary_from_file, 
    save_word_pools_to_file,
    filter_words_by_category,
    validate_word_entry,
    cleanup_audio_file,
    get_category_statistics,
)

from word_widget import create_word_widget

# Constants
# Configure basic logging for the app. Honor SHOW_DEBUG or LOG_LEVEL env vars.
log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
if os.environ.get("SHOW_DEBUG", "0") == "1":
    log_level = "DEBUG"
try:
    logging.basicConfig(level=getattr(logging, log_level, logging.INFO), format='%(asctime)s %(levelname)s:%(name)s: %(message)s')
except Exception:
    # If logging setup fails for any reason, proceed without raising.
    pass

# Module logger for this app
logger = logging.getLogger(__name__)
db_list = ["level1_words.db", "level2_words.db", "level3_words.db"]
db1, db2, db3 = db_list

db_file = db1
conn1 = sqlite3.connect(db1)
cursor1 = conn1.cursor()


st.title("My Vocabulary Builder")

st.header("Welcome to My Vocabulary Builder!")
st.subheader("Enhance your vocabulary with ease")

# Level Selection in main area
st.markdown("### 🎯 Select Your Learning Level")
col1, col2, col3 = st.columns(3)

with col1:
    if st.button("📚 **Level 1: Beginner**\n\nBasic vocabulary with common everyday words", key="level1"):
        st.session_state.selected_level = 1

with col2:
    if st.button("📖 **Level 2: Intermediate**\n\nMore challenging words for advancing learners", key="level2"):
        st.session_state.selected_level = 2

with col3:
    if st.button("🎓 **Level 3: Advanced**\n\nSophisticated vocabulary for expert learners", key="level3"):
        st.session_state.selected_level = 3

# Initialize session state
if 'selected_level' not in st.session_state:
    st.session_state.selected_level = 1

# Display current level
current_level = st.session_state.selected_level
st.info(f"🎯 **Current Level: {current_level}** - {LEVEL_DESCRIPTIONS[current_level]}")

st.sidebar.title("Navigation")

# Configuration
word_file = DEFAULT_VOCABULARY_FILE
category_list = DEFAULT_CATEGORIES
word_list = []

st.write("Use the sidebar to navigate through different sections.")

# Add a button to load predefined word pools for selected level
if st.button(f"📚 Load Level {current_level} Vocabulary (160 words)", help=f"Load 20 words for each category at Level {current_level}"):
    word_pools = load_word_pools_from_db(current_level)
    #print(f"Loaded word pools: {word_pools}")
    if word_pools:
        success = save_word_pools_to_file(word_pools, word_file)
        # print(f"Word file path: {word_file}")
        if success:
            st.success(f"✅ Successfully loaded Level {current_level} vocabulary with 160 words across all categories!")
            st.info("Navigate to 'View Words' to see the loaded vocabulary.")
        else:
            st.error("❌ Error loading sample vocabulary.")
    else:
        st.error(f"❌ Could not load Level {current_level} word pools from JSON file.")

select = st.sidebar.radio("Select Your action", ["Add Word", "View Words"])
if select == "Add Word":
    pass  # The existing "Add Word" code moved to pages/01_add_word.py
            
elif select == "View Words":
    selected_category = st.sidebar.radio("Select a Category", ["All"] + category_list, horizontal=True)
    selected_category = selected_category.lower()
    # Add speed selection in sidebar
    st.sidebar.markdown("---")
    st.sidebar.markdown("🔊 **Voice Speed Settings**")
    selected_speed = st.sidebar.radio(
        "Select Pronunciation Speed:",
        options=SPEED_OPTIONS,
        format_func=lambda x: SPEED_LABELS[x],
        help="Choose speed for pronunciation practice"
    )
    
    st.subheader(f"Here are the words in your vocabulary list for {selected_category}:")
    st.caption("Use the FastAPI web app for interactive word cards and media.")
    if current_level ==1:
        db_name = db1
    elif current_level ==2:
        db_name = db2
    else:
        db_name = db3
        
    if selected_category:
        # print(word_file)
        # Load words from file using main.py function
        all_words = load_vocabulary_from_file(word_file)
        # print(f"data from file for filtering Process:\nn {all_words}")
        # Filter words by category using main.py function
        if selected_category == "all":
            filtered_words = all_words
        else:
            filtered_words = filter_words_by_category(all_words, selected_category)
        # filtered_words = all_words  # Show all words regardless of category for testing
        if filtered_words:
            for idx, entry in enumerate(filtered_words):
                # print(f"Processing entry for widget display: {entry}")
                # Determine a stable key id for this entry: prefer an `id` if present, otherwise use word
                key_id_raw = entry.get('id') or entry.get('word') or str(idx)
                key_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(key_id_raw))[:60]
                with st.container():
                    # Create columns for word and play buttons
                    col1, col2 = st.columns([4, 1])
                    
                    with col1:
                        # Render the word card (meaning, expressions, phrase, video)
                        # print(entry)
                        st.markdown(create_word_widget(entry, editable_expressions=False), unsafe_allow_html=True)
                        # Simple card with visual border using Streamlit components
                        # ...existing code...
                    with col2:
                        st.markdown("<br>", unsafe_allow_html=True)  # Add some spacing
                       
                        # Play button for the word
                        # Use stable key derived from entry id/word so Streamlit detects clicks across reruns
                        # additional random_suffix to avoid key collisions in case of duplicate words
                        random_suffix = uuid.uuid4().hex[:6]
                        if st.button("🔊 Word", key=f"word_{key_id}_{random_suffix}"):
                            st.info(f"Generating audio for word: {entry['word']}")
                            # Sanitize filename and include a unique suffix for the generated file
                            safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", entry['word'])[:50]
                            filename = f"word_{safe_name}_{uuid.uuid4().hex}"
                            logger.debug(f"Word button clicked (key={key_id}) - filename={filename}")
                            audio_file = create_audio_file(entry['word'], filename, is_phrase=False, speed=selected_speed)
                            if audio_file and os.path.exists(audio_file):
                                # Pick MIME type based on extension
                                ext = os.path.splitext(audio_file)[1].lower()
                                mime = 'audio/wav' if ext == '.wav' else ('audio/mpeg' if ext in ['.mp3', '.mpeg'] else None)
                                with open(audio_file, 'rb') as audio:
                                    st.audio(audio.read(), format=mime)
                                cleanup_audio_file(audio_file)
                            else:
                                st.error(f"Audio generation failed for '{entry['word']}' (file: {audio_file})")
                                logger.debug(f"Audio generation failed for key={key_id}, file={audio_file}")
                        
                        # Play button for the phrase
                        phrase = entry.get('phrase', '')
                        random_suffix = uuid.uuid4().hex[:6]
                        if phrase and st.button("🔊 Phrase", key=f"phrase_{key_id}_{random_suffix}"):
                            st.info(f"Generating audio for phrase: {phrase}")
                            safe_phrase = re.sub(r"[^A-Za-z0-9_-]", "_", phrase)[:50]
                            filename = f"phrase_{safe_phrase}_{uuid.uuid4().hex}"
                            logger.debug(f"Phrase button clicked (key={key_id}) - filename={filename}")
                            audio_file = create_audio_file(phrase, filename, is_phrase=True, speed=selected_speed)
                            if audio_file and os.path.exists(audio_file):
                                ext = os.path.splitext(audio_file)[1].lower()
                                mime = 'audio/wav' if ext == '.wav' else ('audio/mpeg' if ext in ['.mp3', '.mpeg'] else None)
                                with open(audio_file, 'rb') as audio:
                                    st.audio(audio.read(), format=mime)
                                cleanup_audio_file(audio_file)
                            else:
                                st.error(f"Audio generation failed for phrase (file: {audio_file})")
                                logger.debug(f"Phrase audio generation failed for key={key_id}, file={audio_file}")
                        
                        st.markdown("<br>", unsafe_allow_html=True)
                        # additional random_suffix to avoid key collisions in case of duplicate words
                        random_suffix = uuid.uuid4().hex[:6]
                        if st.button("Delete", key=f"delete_{key_id}_{random_suffix}", help="Delete this word from vocabulary"):
                            # Get the proper category name for database operation
                            db_category = entry.get('category', selected_category).lower()
                            word = entry['word']
                            # Debug information
                            st.info(f"🔍 Debug: Attempting to delete '{word}' from '{db_category}' in '{db_name}'")
                            
                            
                            # Also delete from the vocabulary.txt file to keep them in sync
                                                        
                            result = delete_word_by_id(db_name, db_category, entry['id'])
                            if result:
                                st.success(f"✅ '{word}' has been deleted from both database and vocabulary file.")
                                st.rerun()  # Refresh the page to update the list
                            else:    
                                st.error(f"❌ Error deleting word: {str(e)}")
                                # Show available tables for debugging
                                try:
                                    from utils.sql_manager import get_categories_from_db
                                    available_tables = get_categories_from_db(db_name)
                                    st.error(f"Available tables in {db_name}: {available_tables}")
                                except:
                                    pass        
                        # Spacer (avoids duplicated Phrase/Delete block)
                        st.markdown("<br>", unsafe_allow_html=True)
        else:
            st.info("No words added yet for this category. Go to 'Add Word' to start building your vocabulary.")
    else:
        st.info("Please select a category to view words.")