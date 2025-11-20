import ray
import requests
import json
import logging
import sys
import os
import time
import re
from tqdm import tqdm

# --- Configuration ---

# Directories
INPUT_DIR = "/home/lab-29/Downloads/test_dataset"
OUTPUT_FILE = "/home/lab-29/Downloads/rag_generated_queries_final.jsonl"

# Ollama Config
OLLAMA_PORT = 11434
OLLAMA_MODEL = "gpt-oss:20b"  # Ensure you have run 'ollama pull llama3'
API_TIMEOUT_SECONDS = 300
MAX_RETRIES = 2

# Prompts
SYSTEM_PROMPT = (
    "You are an expert RAG benchmark generator. "
    "Your entire response MUST be a single, valid JSON object. "
    "Do not include any markdown formatting (like ```json), explanations, or greetings. "
    "Your task is to generate a complex search query based on the provided text segments. "
    "The query MUST require synthesizing information from at least 3 different segments (Beginning, Middle, and End). "
    "You must also rank the files by relevance. "
    "The JSON object must keys: 'query', 'relevant_docs' (list of filenames), and 'reasoning'."
)

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# --- Helper Functions ---

def get_grouped_files(directory):
    """Groups files by document ID (category_id)."""
    if not os.path.exists(directory):
        raise FileNotFoundError(f"Directory {directory} does not exist.")

    grouped_docs = {}
    pattern = re.compile(r"(.+)_\d+\.txt$")
    all_files = sorted(os.listdir(directory))
    
    for filename in all_files:
        match = pattern.match(filename)
        if match:
            group_id = match.group(1)
            if group_id not in grouped_docs:
                grouped_docs[group_id] = []
            grouped_docs[group_id].append(filename)
            
    return grouped_docs

def read_file_content(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read().strip()

# --- Ray Remote Function ---

@ray.remote(max_retries=0)
def process_document_group(group_id, filenames, input_dir):
    """
    Processes a group of 5 files.
    1. Reads content.
    2. Constructs User Prompt.
    3. Calls Ollama.
    4. Cleans and parses JSON.
    """
    try:
        # 1. Read and Sort Content
        # Ensure order 0 -> 4
        filenames.sort(key=lambda x: int(x.split('_')[-1].split('.')[0]))
        
        context_text = ""
        for fname in filenames:
            content = read_file_content(os.path.join(input_dir, fname))
            # Truncate to avoid context limit issues
            clean_content = content.replace("\n", " ")[:1000]
            context_text += f"--- [CHUNK] Filename: {fname} ---\n{clean_content}\n\n"

        user_prompt = f"Here are the 5 document chunks:\n\n{context_text}"

        # 2. Prepare API Call
        api_url = f"http://127.0.0.1:{OLLAMA_PORT}/api/generate"
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": user_prompt,
            "system": SYSTEM_PROMPT,
            "stream": False,
            "options": {"temperature": 0.1} # Low temp for consistent JSON
        }

        # 3. Execute with Retries
        response = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                response = requests.post(api_url, json=payload, timeout=API_TIMEOUT_SECONDS)
                response.raise_for_status()
                break
            except requests.exceptions.RequestException as e:
                logging.warning(f"Attempt {attempt+1} failed for {group_id}: {e}")
                time.sleep(2)
        
        if response is None:
            return (group_id, {"error": "API_FAILURE", "raw": "Failed to connect to Ollama"})

        # 4. Robust JSON Extraction
        try:
            response_json = response.json()
            raw_llm_text = response_json.get("response", "")
            
            # Attempt 1: Direct Parse
            try:
                final_json = json.loads(raw_llm_text)
            except json.JSONDecodeError:
                # Attempt 2: Regex Extraction (The "Magic" Fix)
                # Looks for the first '{' and the last '}'
                match = re.search(r'(\{.*\})', raw_llm_text, re.DOTALL)
                if match:
                    final_json = json.loads(match.group(1))
                else:
                    raise ValueError("No JSON object found in response")

            return (group_id, {"status": "success", "data": final_json})

        except Exception as e:
            logging.error(f"JSON Parse Error for {group_id}: {e}")
            return (group_id, {"error": "PARSE_ERROR", "raw": raw_llm_text})

    except Exception as e:
        logging.error(f"Worker Error for {group_id}: {e}")
        return (group_id, {"error": "WORKER_ERROR", "details": str(e)})


# --- Main Execution ---

def main():
    # Init Ray
    if ray.is_initialized():
        ray.shutdown()
    ray.init(logging_level=logging.ERROR)
    logging.info("Ray cluster connected.")

    # Load Data
    grouped_docs = get_grouped_files(INPUT_DIR)
    logging.info(f"Found {len(grouped_docs)} document groups to process.")

    # Dispatch Tasks
    task_refs = []
    for group_id, filenames in grouped_docs.items():
        if len(filenames) == 5:
            task_refs.append(process_document_group.remote(group_id, filenames, INPUT_DIR))

    # Collect Results
    results_buffer = []
    
    with tqdm(total=len(task_refs), desc="Processing Groups") as pbar:
        while task_refs:
            ready_refs, remaining_refs = ray.wait(task_refs, num_returns=1)
            
            for result_id in ready_refs:
                group_id, result = ray.get(result_id)
                
                if "error" in result:
                    logging.error(f"Failed {group_id}: {result['error']}")
                    # Optionally save error logs here
                else:
                    # Success format
                    output_obj = {
                        "group_id": group_id,
                        "rag_data": result["data"]
                    }
                    results_buffer.append(output_obj)
                
                pbar.update(1)
            
            task_refs = remaining_refs

    # Write to File
    logging.info(f"Writing {len(results_buffer)} successful results to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        for item in results_buffer:
            f.write(json.dumps(item) + '\n')

    ray.shutdown()
    logging.info("Done.")

if __name__ == "__main__":
    main()
