import os
import json
import math

# ================= CONFIGURATION =================
SOURCE_DIR = "/home/lab-29/Downloads/filtered_dataset"
OUTPUT_DIR = "/home/lab-29/Downloads/split_dataset"
# =================================================

def get_clean_text(file_path, category):
    """Extracts raw text based on file type."""
    try:
        if category == "eu":
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        
        elif category == "jeopardy":
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Join all snippets
                return "\n".join([r.get('snippet', '') for r in data.get('search_results', [])])
        
        elif category == "context":
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Join all sentences from all sections
                text_parts = []
                for item in data.get('context', []):
                    if len(item) > 1:
                        text_parts.extend(item[1])
                return "\n".join(text_parts)
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return ""

def split_text_equally(text, n=5):
    """Splits text into exactly n parts by character count."""
    if not text: return [""] * n
    
    length = len(text)
    chunk_size = math.ceil(length / n)
    
    chunks = []
    for i in range(0, length, chunk_size):
        chunks.append(text[i : i + chunk_size])
    
    # Ensure we have exactly n chunks (handle rounding or empty)
    while len(chunks) < n:
        chunks.append("")
    
    # Trim if we somehow got more (rare with math.ceil)
    return chunks[:n]

def main():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        print(f"Created {OUTPUT_DIR}")

    doc_id_counter = 0
    
    for category in ["jeopardy", "context", "eu"]:
        source_path = os.path.join(SOURCE_DIR, category)
        if not os.path.exists(source_path):
            print(f"Skipping {category} (Folder not found)")
            continue
            
        print(f"Splitting {category}...")
        files = sorted(os.listdir(source_path))
        
        for filename in files:
            file_path = os.path.join(source_path, filename)
            
            # Get Full Text
            full_text = get_clean_text(file_path, category)
            
            if len(full_text) < 100: 
                continue # Skip empty/corrupt files
            
            # Split into 5
            chunks = split_text_equally(full_text, 5)
            
            # Save 5 individual txt files
            for i, chunk in enumerate(chunks):
                # Naming: category_DocID_chunkID.txt
                # Example: jeopardy_0_0.txt
                out_name = f"{category}_{doc_id_counter}_{i}.txt"
                out_path = os.path.join(OUTPUT_DIR, out_name)
                
                with open(out_path, 'w', encoding='utf-8') as f:
                    f.write(chunk)
            
            doc_id_counter += 1
            
            if doc_id_counter % 500 == 0:
                print(f"  Split {doc_id_counter} documents so far...")

    print(f"--- COMPLETE ---")
    print(f"Total Original Documents Processed: {doc_id_counter}")
    print(f"Total Chunk Files Created: {doc_id_counter * 5}")

if __name__ == "__main__":
    main()
