from pydantic import BaseModel


class BatchJobInfo(BaseModel):
    job_id: str
    status: str
    total_rows: int | None = None
