
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.simulator.service import simulator


router = APIRouter(
    prefix="/v1/simulator",
    tags=["Machine Simulator"]
)


# Request validation schema
class SimulatorDownloadRequest(BaseModel):

    machine_id: str

    last_processed_cursor: int = Field(
        ge=0
    )


# POST: Request a CSV snapshot
@router.post("/download")
def download_machine_events(
    request: SimulatorDownloadRequest
):

    try:

        metadata = simulator.create_snapshot(
            machine_id=request.machine_id,
            last_processed_cursor=request.last_processed_cursor
        )

        # No new events available
        if metadata is None:

            return Response(
                status_code=204
            )

        return metadata

    except ValueError:

        raise HTTPException(
            status_code=404,
            detail="Unknown machine"
        )


# GET: Download CSV snapshot
@router.get("/files/{file_name}")
def get_simulator_file(file_name: str):

    csv_content = simulator.get_snapshot(file_name)

    if csv_content is None:

        raise HTTPException(
            status_code=404,
            detail="CSV file not found"
        )

    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition":
            f'attachment; filename="{file_name}"'
        }
    )
