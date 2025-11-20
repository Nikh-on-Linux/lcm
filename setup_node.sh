#!/bin/bash

# --- CONFIGURATION ---
ROUTER_IP="172.25.120.212"
ROUTER_PORT="4032"
BASE_DIR="$HOME/lcm/slaves"
VENV_DIR="$BASE_DIR/venv"
WORKER_SCRIPT="$BASE_DIR/worker.py"
START_SCRIPT="$BASE_DIR/run.sh"

# Colors for pretty output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🚀 Starting LCM Worker Node Setup...${NC}"

# 1. Create Directory Structure
echo -e "${BLUE}📂 Creating directory structure at $BASE_DIR...${NC}"
mkdir -p "$BASE_DIR"

# 2. System Dependency Check (Debian/Ubuntu specific)
# We assume python3 is installed. We check for venv support.
echo -e "${BLUE}🔍 Checking Python environment...${NC}"
if ! python3 -m venv --help > /dev/null 2>&1; then
    echo "⚠️  Python3 venv module not found. Attempting to install..."
    sudo apt-get update && sudo apt-get install -y python3-venv python3-pip
else
    echo -e "${GREEN}✅ Python3 venv is ready.${NC}"
fi

# 3. Create Virtual Environment
if [ ! -d "$VENV_DIR" ]; then
    echo -e "${BLUE}📦 Creating virtual environment...${NC}"
    python3 -m venv "$VENV_DIR"
else
    echo -e "${GREEN}✅ Virtual environment already exists.${NC}"
fi

# 4. Install Python Dependencies
echo -e "${BLUE}⬇️  Installing dependencies (requests)...${NC}"
"$VENV_DIR/bin/pip" install requests > /dev/null

# 5. Generate worker.py (Dynamic Creation)
echo -e "${BLUE}📝 Generating worker.py with Router IP: $ROUTER_IP:$ROUTER_PORT...${NC}"

# We use 'EOF' (quoted) to prevent BASH from trying to expand python variables like {x}
# But we need to inject ROUTER_IP, so we use standard EOF and escape the python $ symbols.
cat << EOF > "$WORKER_SCRIPT"
import requests
import time
import sys
import socket

# --- CONFIGURED BY SETUP SCRIPT ---
ROUTER_URL = "http://$ROUTER_IP:$ROUTER_PORT"
OLLAMA_URL = "http://localhost:11434/api/generate"
WORKER_ID = socket.gethostname()

def log(msg):
    print(f"[{WORKER_ID}] {msg}", flush=True)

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
                ollama_res = requests.post(OLLAMA_URL, json=task, timeout=600)
                ollama_res.raise_for_status()
                response_text = ollama_res.json().get("response", "")
            except Exception as e:
                log(f"❌ Ollama Failed: {e}")
                time.sleep(2)
                continue

            duration = round(time.time() - start_time, 2)

            # 3. Submit Result
            submit_payload = {
                "job_id": str(job_id),
                "response": response_text
            }
            
            try:
                requests.post(f"{ROUTER_URL}/submit-job", json=submit_payload)
                log(f"✅ Finished {job_id} in {duration}s")
            except Exception as e:
                log(f"❌ Failed to submit result: {e}")

        except KeyboardInterrupt:
            log("🛑 Worker stopping...")
            sys.exit(0)
        except Exception as e:
            log(f"🔥 Critical Worker Error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    run_worker()
EOF

# 6. Create a convenience runner script
echo -e "${BLUE}🏃 Creating run.sh shortcut...${NC}"
cat << EOF > "$START_SCRIPT"
#!/bin/bash
cd "$BASE_DIR"
source venv/bin/activate
python worker.py
EOF
chmod +x "$START_SCRIPT"

echo -e "${GREEN}✨ Setup Complete! ✨${NC}"
echo -e "To start the worker, simply run:"
echo -e "  ${BLUE}$START_SCRIPT${NC}"
