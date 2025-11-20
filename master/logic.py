import json
import os

# --- 1. LOAD DATA ---
def load_data(filepath):
    print(f"📂 Logic Module: Loading data from {filepath}...")
    with open(filepath, 'r') as f:
        data = json.load(f)
    # Must return a list of dicts
    return data['documents']

# --- 2. PREPARE TASK ---
def prepare_task(doc):
    """
    Input: Raw document dict
    Output: Ollama API payload
    """
    # Example Logic: Custom prompt based on doc type
    if doc.get("type") == "bio":
        system_prompt = "You are a biologist. Summarize this."
    else:
        system_prompt = "You are a helpful assistant."

    return {
        "model": "gpt-oss:20b", # Ensure this model matches what's in `ollama list`
        "prompt": f"Content: {doc['content']}",
        "system": system_prompt,
        "stream": False,
        "options": {
            "num_ctx": 4096,
            "temperature": 0.7
        }
    }

# --- 3. SAVE RESULT ---
def handle_result(job_id, response, metadata=None):
    """
    Input: Job ID, LLM Response, and original Doc Metadata
    """
    output_dir = "processed_docs"
    os.makedirs(output_dir, exist_ok=True)
    
    filename = f"{output_dir}/{job_id}.txt"
    
    with open(filename, "w") as f:
        f.write(f"--- Original Metadata: {metadata} ---\n\n")
        f.write(response)
        
    # Return True to signal success to the router logger
    return filename
