import os
import json
import shutil

# ================= CONFIGURATION =================
# Exact paths provided by you
SOURCE_FOLDERS = {
    "eu": "/home/lab-29/Downloads/final_train/eu",
    "jeopardy": "/home/lab-29/Downloads/final_train/jeopardy",
    "context": "/home/lab-29/Downloads/final_train/context"
}

# Destination where filtered "big" files will be saved
DEST_BASE_DIR = "/home/lab-29/Downloads/filtered_dataset"

# Target: 3000 documents per folder
TARGET_COUNT = 3000 

# Threshold: 4000 chars ≈ 700-800 words.
# When split into 5 chunks, this ensures each chunk has ~150 words (1-2 paragraphs).
MIN_CHAR_LENGTH = 4000 
# =================================================

def get_jeopardy_length(file_path):
    """Calculates length of all snippets combined from Jeopardy JSONs."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # Combine all search snippets into one text string
            full_text = " ".join([res.get('snippet', '') for res in data.get('search_results', [])])
            return len(full_text)
    except Exception:
        return 0

def get_context_length(file_path):
    """Calculates length of all content paragraphs from Context JSONs."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            full_text = ""
            # Structure: [ [Title, [Sentence, Sentence]], ... ]
            for item in data.get('context', []):
                if len(item) > 1:
                    # Join the sentences (which are in the second element of the list)
                    full_text += " ".join(item[1])
            return len(full_text)
    except Exception:
        return 0

def get_eu_length(file_path):
    """Calculates length of raw text file for EU dataset."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return len(f.read())
    except Exception:
        return 0

def process_folders():
    # Create the main destination folder if it doesn't exist
    if not os.path.exists(DEST_BASE_DIR):
        os.makedirs(DEST_BASE_DIR)
        print(f"Created destination directory: {DEST_BASE_DIR}")

    for category, source_path in SOURCE_FOLDERS.items():
        print(f"\n--- Processing {category.upper()} ---")
        print(f"Reading from: {source_path}")
        
        # Create subfolder (e.g., .../filtered_dataset/eu)
        dest_subfolder = os.path.join(DEST_BASE_DIR, category)
        if not os.path.exists(dest_subfolder):
            os.makedirs(dest_subfolder)
            
        selected_count = 0
        
        # Verify source path exists
        if not os.path.exists(source_path):
            print(f"Error: Source path not found: {source_path}")
            continue

        files = os.listdir(source_path)
        print(f"Found {len(files)} files. filtering for size...")

        for filename in files:
            # Stop once we have 3000 good docs
            if selected_count >= TARGET_COUNT:
                break
            
            file_path = os.path.join(source_path, filename)
            
            # Skip directories
            if not os.path.isfile(file_path):
                continue

            current_len = 0
            
            # Calculate length based on file type
            if category == "jeopardy" and filename.endswith(".json"):
                current_len = get_jeopardy_length(file_path)
            elif category == "context" and filename.endswith(".json"):
                current_len = get_context_length(file_path)
            elif category == "eu" and filename.endswith(".txt"):
                current_len = get_eu_length(file_path)
            
            # Check if it meets the 4000 char threshold
            if current_len >= MIN_CHAR_LENGTH:
                shutil.copy2(file_path, os.path.join(dest_subfolder, filename))
                selected_count += 1
                
                if selected_count % 500 == 0:
                    print(f"  Selected {selected_count} / {TARGET_COUNT} files...")

        print(f"Done with {category}. Total selected: {selected_count}")

if __name__ == "__main__":
    process_folders()
