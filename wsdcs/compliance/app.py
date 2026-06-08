from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Dict, Any, List
from wsdcs.storage.mongo_client import get_db
from wsdcs.compliance.erasure import GDPRCleanupJob

app = FastAPI(
    title="WSDCS Compliance API",
    description="GDPR Right-to-Erasure enforcement interface.",
    version="1.0"
)

class ErasureRequest(BaseModel):
    value: str = Field(description="The URL or text content_hash to remove from the datasets.")

class ErasureResponse(BaseModel):
    request_id: str
    status: str
    message: str

@app.get("/")
def read_root():
    return {"name": "WSDCS Compliance API", "status": "active"}

@app.get("/compliance/blacklist", response_model=List[str])
def get_blacklist():
    db = get_db()
    return db.get_erasure_blacklist()

@app.post("/compliance/erasure", response_model=ErasureResponse)
def submit_erasure(req: ErasureRequest, background_tasks: BackgroundTasks):
    db = get_db()
    
    # Check if value already exists
    blacklist = db.get_erasure_blacklist()
    if req.value in blacklist:
        return ErasureResponse(
            request_id=f"req_{hash(req.value)}",
            status="already_registered",
            message="Value is already blacklisted and marked for erasure."
        )

    # Add to blacklist
    success = db.add_to_erasure_blacklist(req.value)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to write request to blacklist.")

    # Trigger background cleanup
    cleanup = GDPRCleanupJob()
    background_tasks.add_task(cleanup.run_purge)

    return ErasureResponse(
        request_id=f"req_{hash(req.value)}",
        status="pending_cleanup",
        message="Erasure request received. Background files cleanup has been scheduled."
    )

@app.post("/compliance/run_cleanup")
def force_cleanup():
    cleanup = GDPRCleanupJob()
    result = cleanup.run_purge()
    return {"message": "Cleanup job finished successfully.", "result": result}
