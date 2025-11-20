import asyncio
import logging
import importlib.util
import sys
from contextlib import asynccontextmanager
from typing import Dict, Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

# --- CONFIGURATION ---
LOGIC_FILE = "logic.py"
DATA_FILE = "./data/testdata.json"

# --- LOGGING SETUP ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("router.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("Router")

# --- DYNAMIC IMPORT ---
def load_team_logic():
    try:
        spec = importlib.util.spec_from_file_location("team_logic", LOGIC_FILE)
        module = importlib.util.module_from_spec(spec)
        sys.modules["team_logic"] = module
        spec.loader.exec_module(module)
        logger.info("✅ Team Logic module loaded successfully.")
        return module
    except Exception as e:
        logger.critical(f"❌ Failed to load logic.py: {e}")
        sys.exit(1)

logic = load_team_logic()

# --- QUEUE MANAGER ---
class JobManager:
    def __init__(self):
        self.queue = [] 
        self.processing = {} # {job_id: raw_doc}
        self.lock = asyncio.Lock() # The "Worker Queue" mechanism
        self.completed_count = 0

    async def load_initial_jobs(self):
        try:
            raw_data = logic.load_data(DATA_FILE)
            async with self.lock:
                self.queue = raw_data
            logger.info(f"📚 Loaded {len(self.queue)} jobs into memory.")
        except Exception as e:
            logger.error(f"Failed to load data: {e}")

    async def get_next_job(self) -> Dict[str, Any]:
        """
        Thread-safe pop from queue. 
        Handles the 'same time request' issue using async lock.
        """
        async with self.lock:
            if not self.queue:
                return None
            
            # Pop the raw document
            raw_doc = self.queue.pop(0)
            job_id = raw_doc.get("id", "unknown")
            
            # Track it (in case we need to retry later)
            self.processing[job_id] = raw_doc
            
            # Transform using Team Logic
            try:
                payload = logic.prepare_task(raw_doc)
                payload['job_id'] = job_id # Inject ID for tracking
                return payload
            except Exception as e:
                logger.error(f"Logic Error in prepare_task for {job_id}: {e}")
                return None

    async def complete_job(self, job_id: str, response: str):
        async with self.lock:
            if job_id in self.processing:
                raw_doc = self.processing.pop(job_id)
                try:
                    # Save using Team Logic
                    saved_path = logic.handle_result(job_id, response, raw_doc)
                    self.completed_count += 1
                    logger.info(f"💾 Job {job_id} completed & saved to {saved_path}. ({len(self.queue)} remaining)")
                    return True
                except Exception as e:
                    logger.error(f"Logic Error in handle_result for {job_id}: {e}")
                    return False
            else:
                logger.warning(f"⚠️ Received result for unknown/timed-out job: {job_id}")
                return False

job_manager = JobManager()

# --- API SERVER ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await job_manager.load_initial_jobs()
    yield
    # Shutdown (optional cleanup)
    logger.info("🛑 Router shutting down.")

app = FastAPI(lifespan=lifespan)

class ResultSchema(BaseModel):
    job_id: str
    response: str

@app.get("/next-job")
async def get_job():
    job = await job_manager.get_next_job()
    if not job:
        return {"status": "empty"}
    return job

@app.post("/submit-job")
async def submit_job(data: ResultSchema):
    success = await job_manager.complete_job(data.job_id, data.response)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to process result")
    return {"status": "ack"}

if __name__ == "__main__":
    # Run on 0.0.0.0 so LAN machines can connect
    uvicorn.run(app, host="0.0.0.0", port=4032)
