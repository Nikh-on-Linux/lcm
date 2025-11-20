import requests
import time
import sys
import socket

# --- CONFIGURATION ---
# REPLACE WITH YOUR ROUTER'S LAN IP (e.g., 192.168.1.50)
ROUTER_URL = "http://172.25.120.212:4032" 
OLLAMA_URL = "http://localhost:11434/api/generate"

WORKER_ID = socket.gethostname()

def log(msg):
    print(f"[{WORKER_ID}] {msg}")

def run_worker():
    log(f"🚀 Connecting to Router at {ROUTER_URL}")
    
    while True:
        try:
            # 1. Request Task
            try:
                res = requests.get(f"{ROUTER_URL}/next-job", timeout=5)
                if res.status_code != 200:
                    log(f"⚠️ Router Error: {res.status_code}")
                    time.sleep(5)
                    continue
            except requests.exceptions.ConnectionError:
                log("❌ Cannot connect to Router. Retrying in 10s...")
                time.sleep(10)
                continue

            task = res.json()

            if task.get("status") == "empty":
                log("💤 No jobs available. Sleeping 5s...")
                time.sleep(5)
                continue

            # 2. Process Task
            job_id = task.pop("job_id")
            log(f"⚙️ Processing Job: {job_id} | Model: {task.get('model')}")

            start_time = time.time()
            
            # Hit Ollama
            try:
                ollama_res = requests.post(OLLAMA_URL, json=task, timeout=300) # 5 min timeout for LLM
                ollama_res.raise_for_status()
                response_text = ollama_res.json().get("response", "")
            except Exception as e:
                log(f"❌ Ollama Failed: {e}")
                # Optional: Send failure signal back to router here if desired
                time.sleep(2)
                continue

            duration = round(time.time() - start_time, 2)

            # 3. Submit Result
            submit_payload = {
                "job_id": job_id,
                "response": response_text
            }
            
            requests.post(f"{ROUTER_URL}/submit-job", json=submit_payload)
            log(f"✅ Finished {job_id} in {duration}s")

        except KeyboardInterrupt:
            log("🛑 Worker stopping...")
            sys.exit(0)
        except Exception as e:
            log(f"🔥 Critical Worker Error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    run_worker()
