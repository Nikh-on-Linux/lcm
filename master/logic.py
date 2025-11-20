import json
import os
import re
import logging

# --- CONFIGURATION FROM TEAM SCRIPT ---
SYSTEM_PROMPT = (
    "You are an expert RAG benchmark generator. "
    "Your entire response MUST be a single, valid JSON object. "
    "Do not include any markdown formatting (like ```json), explanations, or greetings. "
    "Your task is to generate a complex search query based on the provided text segments. "
    "The query MUST require synthesizing information from at least 3 different segments (Beginning, Middle, and End). "
    "You must also rank the files by relevance. "
    "The JSON object must keys: 'query', 'relevant_docs' (list of filenames), and 'reasoning'."
)

def load_data(filepath):
    """
    Replicates the file grouping logic (groups of 5 by ID regex).
    'filepath' is 'dataset.json' which contains the 'input_dir' path.
    """
    print(f"📂 Logic Module: Reading config from {filepath}...")
    with open(filepath, 'r') as f:
        config = json.load(f)
    
    # Use the directory from your team's config
    input_dir = config.get("input_dir", "/home/lab-29/Downloads/test_dataset")
    
    if not os.path.exists(input_dir):
        print(f"❌ Error: Input directory {input_dir} not found.")
        return []

    # --- TEAM LOGIC: Group files by ID ---
    grouped_docs = {}
    pattern = re.compile(r"(.+)_\d+\.txt$")
    
    try:
        all_files = sorted(os.listdir(input_dir))
    except FileNotFoundError:
        print(f"❌ Directory not found: {input_dir}")
        return []

    for filename in all_files:
        match = pattern.match(filename)
        if match:
            group_id = match.group(1)
            if group_id not in grouped_docs:
                grouped_docs[group_id] = []
            grouped_docs[group_id].append(filename)

    job_queue = []
    
    # --- TEAM LOGIC: Create chunks and sort ---
    for group_id, filenames in grouped_docs.items():
        if len(filenames) == 5:
            # Sort 0->4 (Crucial step from team script)
            filenames.sort(key=lambda x: int(x.split('_')[-1].split('.')[0]))
            
            # Read content now to send to workers
            chunk_data = []
            for fname in filenames:
                path = os.path.join(input_dir, fname)
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    # Truncate to avoid context limit issues (from team script)
                    clean_content = content.replace("\n", " ")[:1000]
                    chunk_data.append({"filename": fname, "content": clean_content})

            # Create the Job Object
            job_queue.append({
                "id": group_id,
                "chunks": chunk_data
            })
            
    print(f"✅ Prepared {len(job_queue)} RAG benchmark jobs (groups of 5).")
    return job_queue

def prepare_task(job_data):
    """
    Constructs the prompt exactly as the team script does.
    Input: A job dictionary containing 5 chunks.
    """
    context_text = ""
    for chunk in job_data["chunks"]:
        context_text += f"--- [CHUNK] Filename: {chunk['filename']} ---\n{chunk['content']}\n\n"

    user_prompt = f"Here are the 5 document chunks:\n\n{context_text}"

    return {
        "model": "gpt-oss:20b",
        "prompt": user_prompt,
        "system": SYSTEM_PROMPT,
        "stream": False,
        "options": {
            "temperature": 0.1 # Low temp for consistent JSON
        }
    }

def handle_result(job_id, response, original_job_data):
    """
    Implements the 'Robust JSON Extraction' from the team script.
    """
    output_dir = "rag_results"
    os.makedirs(output_dir, exist_ok=True)
    
    final_json = None
    parse_error = False

    # --- TEAM LOGIC: Robust JSON Extraction ---
    try:
        # Attempt 1: Direct Parse
        final_json = json.loads(response)
    except json.JSONDecodeError:
        # Attempt 2: Regex Extraction (The "Magic" Fix)
        match = re.search(r'(\{.*\})', response, re.DOTALL)
        if match:
            try:
                final_json = json.loads(match.group(1))
            except:
                parse_error = True
        else:
            parse_error = True

    # Save Result
    filename = f"{output_dir}/{job_id}.json"
    
    with open(filename, "w", encoding='utf-8') as f:
        if final_json:
            # Success: Save the structured data
            output_obj = {
                "group_id": job_id,
                "rag_data": final_json
            }
            json.dump(output_obj, f, indent=2)
        else:
            # Failure: Save raw text so you don't lose the compute
            f.write(f"FAILED_TO_PARSE\n\n{response}")
            return f"{filename} (PARSE ERROR)"
            
    return filename