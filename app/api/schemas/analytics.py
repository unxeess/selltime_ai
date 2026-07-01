from pydantic import BaseModel


class DatasetStatusResponse(BaseModel):
    dataset_exists: bool
    dataset_path: str
