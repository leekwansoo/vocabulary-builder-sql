import sqlite3
import json
from contextlib import closing

DEFAULT_CATEGORIES = ["General", "Science", "Business", "Literature", "Travel", "History", "Geography", "Health", "Nature"]
category_list = {cat.lower() for cat in DEFAULT_CATEGORIES}
DB_NAMES = ["level1_words.db", "level2_words.db", "level3_words.db"]
db1, db2, db3 = DB_NAMES
# 🔧 Connect to a specific database
def connect(db_name):
    return sqlite3.connect(db_name)

# 🏗️ Create table in the selected database
def create_table(db_name, category):
    conn = connect(db_name)
    cursor = conn.cursor()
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
    conn.commit()
    conn.close()
    
def get_categories_from_db(db_name):
    conn = connect(db_name)
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    # Exclude internal sqlite tables (like sqlite_sequence) and return a stable sorted list
    categories = [row[0] for row in cursor.fetchall() if not row[0].startswith('sqlite_')]
    conn.close()
    return sorted(categories)

# ➕ Add a word to a specific category in a specific database
def add_word_to_db(db_name, category, entry):
    conn = connect(db_name)
    cursor = conn.cursor()
    categories = get_categories_from_db(db_name)
    if category not in categories:
        create_table(db_name, category)

    # Ensure the table has the expected columns. Older tables may store JSON in a
    # `data` column (legacy format). Detect and migrate if necessary.
    try:
        cursor.execute(f"PRAGMA table_info({category})")
        cols_info = cursor.fetchall()
        existing_cols = [col[1] for col in cols_info]
    except Exception:
        existing_cols = []

    missing_cols = [c for c in ("word", "meaning", "phrase", "expressions", "media") if c not in existing_cols]

    # If legacy `data` column exists, migrate JSON payloads into new columns
    if "data" in existing_cols and missing_cols:
        # Add missing text columns first
        for col in missing_cols:
            try:
                cursor.execute(f"ALTER TABLE {category} ADD COLUMN {col} TEXT")
            except Exception:
                pass
        conn.commit()

        # Now migrate existing rows: read `data` JSON and populate new columns
        try:
            cursor.execute(f"SELECT rowid, data FROM {category}")
            rows = cursor.fetchall()
            for r in rows:
                rowid = r[0]
                data_text = r[1]
                try:
                    payload = json.loads(data_text) if data_text else {}
                except Exception:
                    payload = {}
                word = payload.get("word")
                meaning = payload.get("meaning")
                phrase = payload.get("phrase")
                expressions = json.dumps(payload.get("expressions", []), ensure_ascii=False)
                media = payload.get("media", "")
                try:
                    cursor.execute(f"UPDATE {category} SET word=?, meaning=?, phrase=?, expressions=?, media=? WHERE rowid=?", (word, meaning, phrase, expressions, media, rowid))
                except Exception:
                    # best-effort; continue
                    pass
            conn.commit()
        except Exception:
            pass
        # refresh columns
        cursor.execute(f"PRAGMA table_info({category})")
        cols_info = cursor.fetchall()
        existing_cols = [col[1] for col in cols_info]

    # If columns are still missing, add them (sqlite supports ADD COLUMN)
    for col in ("word", "meaning", "phrase", "expressions", "media"):
        if col not in existing_cols:
            try:
                cursor.execute(f"ALTER TABLE {category} ADD COLUMN {col} TEXT")
            except Exception:
                pass
    conn.commit()

    # If the same word already exists in the table, update that row instead of inserting a duplicate.
    try:
        word_val = entry.get("word")
        if word_val:
            if 'id' in existing_cols:
                cursor.execute(f"SELECT id FROM {category} WHERE word = ? LIMIT 1", (word_val,))
                existing = cursor.fetchone()
                if existing:
                    existing_id = existing[0]
                    # Use update function to keep behavior consistent
                    try:
                        update_word_in_db(db_name, category, existing_id, entry)
                        conn.close()
                        return existing_id
                    except Exception:
                        # fallback to direct update if update_word_in_db fails
                        expressions_json = json.dumps(entry.get("expressions", []), ensure_ascii=False)
                        cursor.execute(f"UPDATE {category} SET word=?, meaning=?, phrase=?, expressions=?, media=? WHERE id=?",
                                       (entry.get("word"), entry.get("meaning"), entry.get("phrase"), expressions_json, entry.get("media", ""), existing_id))
                        conn.commit()
                        conn.close()
                        return existing_id
            else:
                # No `id` column — try matching by rowid
                cursor.execute(f"SELECT rowid FROM {category} WHERE word = ? LIMIT 1", (word_val,))
                existing = cursor.fetchone()
                if existing:
                    existing_rowid = existing[0]
                    expressions_json = json.dumps(entry.get("expressions", []), ensure_ascii=False)
                    cursor.execute(f"UPDATE {category} SET word=?, meaning=?, phrase=?, expressions=?, media=? WHERE rowid=?",
                                   (entry.get("word"), entry.get("meaning"), entry.get("phrase"), expressions_json, entry.get("media", ""), existing_rowid))
                    conn.commit()
                    conn.close()
                    return existing_rowid
    except Exception:
        # If the check/update flow fails for any reason, proceed to insert (best-effort)
        pass

    # Insert the new entry into the (now-upgraded) table
    expressions_json = json.dumps(entry.get("expressions", []), ensure_ascii=False)
    cursor.execute(f'''
        INSERT INTO {category} (word, meaning, phrase, expressions, media)
        VALUES (?, ?, ?, ?, ?)
    ''', (
        entry.get("word"),
        entry.get("meaning"),
        entry.get("phrase"),
        expressions_json,
        entry.get("media", "")
    ))
    conn.commit()
    last_id = cursor.lastrowid
    conn.close()
    # Return the newly inserted row id so callers can sync widget keys to DB rows
    return last_id

def save_word_to_db(db_name, category, entry):
    conn = connect(db_name)
    cursor = conn.cursor()
    categories = get_categories_from_db(db_name)
    if category not in categories:
        create_table(db_name, category)

    # Ensure the table has the expected columns. Older tables may store JSON in a
    # `data` column (legacy format). Detect and migrate if necessary.
    try:
        cursor.execute(f"PRAGMA table_info({category})")
        cols_info = cursor.fetchall()
        existing_cols = [col[1] for col in cols_info]
    except Exception:
        existing_cols = []

    missing_cols = [c for c in ("word", "meaning", "phrase", "expressions", "media") if c not in existing_cols]

    # If legacy `data` column exists, migrate JSON payloads into new columns
    if "data" in existing_cols and missing_cols:
        # Add missing text columns first
        for col in missing_cols:
            try:
                cursor.execute(f"ALTER TABLE {category} ADD COLUMN {col} TEXT")
            except Exception:
                pass
        conn.commit()

        # Now migrate existing rows: read `data` JSON and populate new columns
        try:
            cursor.execute(f"SELECT rowid, data FROM {category}")
            rows = cursor.fetchall()
            for r in rows:
                rowid = r[0]
                data_text = r[1]
                try:
                    payload = json.loads(data_text) if data_text else {}
                except Exception:
                    payload = {}
                word = payload.get("word")
                meaning = payload.get("meaning")
                phrase = payload.get("phrase")
                expressions = json.dumps(payload.get("expressions", []), ensure_ascii=False)
                media = payload.get("media", "")
                try:
                    cursor.execute(f"UPDATE {category} SET word=?, meaning=?, phrase=?, expressions=?, media=? WHERE rowid=?", (word, meaning, phrase, expressions, media, rowid))
                except Exception:
                    # best-effort; continue
                    pass
            conn.commit()
        except Exception:
            pass
        # refresh columns
        cursor.execute(f"PRAGMA table_info({category})")
        cols_info = cursor.fetchall()
        existing_cols = [col[1] for col in cols_info]

    # If columns are still missing, add them (sqlite supports ADD COLUMN)
    for col in ("word", "meaning", "phrase", "expressions", "media"):
        if col not in existing_cols:
            try:
                cursor.execute(f"ALTER TABLE {category} ADD COLUMN {col} TEXT")
            except Exception:
                pass
    conn.commit()

    # If the same word already exists in the table, update that row instead of inserting a duplicate.
    try:
        word_val = entry.get("word")
        if word_val:
            if 'id' in existing_cols:
                cursor.execute(f"SELECT id FROM {category} WHERE word = ? LIMIT 1", (word_val,))
                existing = cursor.fetchone()
                if existing:
                    existing_id = existing[0]
                    # Use update function to keep behavior consistent
                    try:
                        update_word_in_db(db_name, category, existing_id, entry)
                        conn.close()
                        return existing_id
                    except Exception:
                        # fallback to direct update if update_word_in_db fails
                        expressions_json = json.dumps(entry.get("expressions", []), ensure_ascii=False)
                        cursor.execute(f"UPDATE {category} SET word=?, meaning=?, phrase=?, expressions=?, media=? WHERE id=?",
                                       (entry.get("word"), entry.get("meaning"), entry.get("phrase"), expressions_json, entry.get("media", ""), existing_id))
                        conn.commit()
                        conn.close()
                        return existing_id
            else:
                # No `id` column — try matching by rowid
                cursor.execute(f"SELECT rowid FROM {category} WHERE word = ? LIMIT 1", (word_val,))
                existing = cursor.fetchone()
                if existing:
                    existing_rowid = existing[0]
                    expressions_json = json.dumps(entry.get("expressions", []), ensure_ascii=False)
                    cursor.execute(f"UPDATE {category} SET word=?, meaning=?, phrase=?, expressions=?, media=? WHERE rowid=?",
                                   (entry.get("word"), entry.get("meaning"), entry.get("phrase"), expressions_json, entry.get("media", ""), existing_rowid))
                    conn.commit()
                    conn.close()
                    return existing_rowid
    except Exception:
        # If the check/update flow fails for any reason, proceed to insert (best-effort)
        pass

    # Insert the new entry into the (now-upgraded) table
    expressions_json = json.dumps(entry.get("expressions", []), ensure_ascii=False)
    cursor.execute(f'''
        INSERT INTO {category} (word, meaning, phrase, expressions, media)
        VALUES (?, ?, ?, ?, ?)
    ''', (
        entry.get("word"),
        entry.get("meaning"),
        entry.get("phrase"),
        expressions_json,
        entry.get("media", "")
    ))
    conn.commit()
    last_id = cursor.lastrowid
    conn.close()
    # Return the newly inserted row id so callers can sync widget keys to DB rows
    return last_id

# 📖 View words from a category in a specific database
def view_words_from_db(db_name, category):
    print(f"Viewing words from category '{category}' in database '{db_name}'")
    conn = connect(db_name)
    cursor = conn.execute(f'SELECT * FROM {category}')
    words = []
    for row in cursor.fetchall():
        word ={
            "id": row[0],
            "word": row[1],
            "meaning": row[2],
            "phrase": row[3],
            "expressions": json.loads(row[4]),
            "media": row[5],
            "category": category
        }
        words.append(word)
    conn.close()
    return words

def load_vocabulary_from_db(db_name, category):
    print(f"Loading vocabulary from category '{category}' in database '{db_name}'")
    words = []
    table = '"' + category.replace('"', '""') + '"'
    with closing(connect(db_name)) as conn:
        columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        if "media" in columns and "video" in columns:
            media_column = "COALESCE(media, video)"
        elif "media" in columns:
            media_column = "media"
        else:
            media_column = "video"
        cursor = conn.execute(
            f'SELECT id, word, meaning, phrase, expressions, {media_column} FROM {table}'
        )
        for row in cursor.fetchall():
            word ={
                "id": row[0],
                "word": row[1],
                "meaning": row[2],
                "phrase": row[3],
                "expressions": json.loads(row[4]),
                "media": row[5],
                "category": category
            }
            words.append(word)
    return words

def update_word_in_db(db_name, category, word_id, updated_entry):
    conn = connect(db_name)
    cursor = conn.cursor()
    cursor.execute(f'''
        UPDATE {category}
        SET word = ?, meaning = ?, phrase = ?, expressions = ?, media = ?
        WHERE id = ?
    ''', (
        updated_entry.get("word"),
        updated_entry.get("meaning"),
        updated_entry.get("phrase"),
        json.dumps(updated_entry.get("expressions", []), ensure_ascii=False),
        updated_entry.get("media", ""),
        word_id
    ))
    conn.commit()
    conn.close()
    return f"✅ Updated word with ID {word_id} in '{category}' in {db_name}"

def delete_word_from_db(db_name, category, word):
    print(f"Deleting word '{word}' from category '{category}' in database '{db_name}'")
    try:
        conn = connect(db_name)
        cursor = conn.cursor()
        
        # Check if the table exists first
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (category,))
        if not cursor.fetchone():
            conn.close()
            raise Exception(f"Table '{category}' does not exist in database '{db_name}'")
        
        # Check if the word exists before deleting
        cursor.execute(f'SELECT COUNT(*) FROM {category} WHERE word = ?', (word,))
        word_count = cursor.fetchone()[0]
        print(f"word_count: {word_count}")
        if word_count == 0:
            conn.close()
            raise Exception(f"Word '{word}' not found in '{category}' table")
        
        # Delete the word
        cursor.execute(f'DELETE FROM {category} WHERE word = ?', (word,))
        rows_affected = cursor.rowcount
        conn.commit()
        conn.close()
        
        if rows_affected > 0:
            return f"✅ Deleted word '{word}' from '{category}' in {db_name}"
        else:
            raise Exception(f"No rows were deleted for word '{word}'")
            
    except Exception as e:
        if 'conn' in locals():
            conn.close()
        raise Exception(f"Database error: {str(e)}")


def delete_word_by_id(db_name, category, word_id):
    """Delete a specific row by its primary id or rowid.

    Returns a success message or raises Exception on failure.
    """
    try:
        conn = connect(db_name)
        cursor = conn.cursor()
        # Determine whether table has an `id` column
        cursor.execute(f"PRAGMA table_info({category})")
        cols_info = cursor.fetchall()
        col_names = [c[1] for c in cols_info]

        if 'id' in col_names:
            cursor.execute(f"DELETE FROM {category} WHERE id = ?", (word_id,))
        else:
            # Fallback to rowid
            cursor.execute(f"DELETE FROM {category} WHERE rowid = ?", (word_id,))

        rows_affected = cursor.rowcount
        conn.commit()
        conn.close()
        if rows_affected > 0:
            return f"✅ Deleted id={word_id} from '{category}' in {db_name}"
        else:
            raise Exception(f"No row with id={word_id} found in {category}")
    except Exception as e:
        if 'conn' in locals():
            conn.close()
        raise Exception(f"Database error: {e}")


def delete_duplicate_words_keep_one(db_name, category, word, keep_first=True):
    """Delete duplicate rows with the same `word` in `category`, keeping one.

    Returns a list of deleted rowids (or ids) for auditing.
    """
    try:
        conn = connect(db_name)
        cursor = conn.cursor()
        cursor.execute(f"SELECT rowid, * FROM {category} WHERE word = ? ORDER BY rowid", (word,))
        rows = cursor.fetchall()
        if not rows:
            conn.close()
            raise Exception(f"Word '{word}' not found in table '{category}'")

        # Keep the first or last depending on keep_first
        to_delete = []
        if len(rows) > 1:
            if keep_first:
                # delete all except the first
                for r in rows[1:]:
                    to_delete.append(r[0])
            else:
                # delete all except the last
                for r in rows[:-1]:
                    to_delete.append(r[0])

        deleted = []
        for rid in to_delete:
            try:
                cursor.execute(f"DELETE FROM {category} WHERE rowid = ?", (rid,))
                if cursor.rowcount > 0:
                    deleted.append(rid)
            except Exception:
                pass

        conn.commit()
        conn.close()
        return deleted
    except Exception as e:
        if 'conn' in locals():
            conn.close()
        raise Exception(f"Database error: {e}")

def load_words2json(db_name, category):
    words = []
    conn = connect(db_name)
    cursor = conn.execute(f'SELECT * FROM {category}')
    for row in cursor.fetchall():
        word = ({
            "id": row[0],
            "word": row[1],
            "meaning": row[2],
            "phrase": row[3],
            "expressions": json.loads(row[4]),
            "media": row[5]
        })
        words.append(word)
    conn.close()
    return words

