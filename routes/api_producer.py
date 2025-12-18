import uuid
from fastapi import APIRouter, File, UploadFile, status, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession
from typing import AsyncGenerator
from pydantic import BaseModel
from typing import Optional

class ImageCompletionRequest(BaseModel):
    image_id: int
    low_url: Optional[str] = None
    medium_url: Optional[str] = None
    high_url: Optional[str] = None

from database import async_session_maker
from models.image import Image

from service.cloudinary_service import CloudinaryService
from service.sqs_service import SQSService
from model_handler.image_model_handler import ImageModelHandler

router = APIRouter(
    prefix="/api/v1",
    tags=["Producer"]
)

@router.post(
    "/image/upload",
    status_code=status.HTTP_200_OK,
    summary="Upload image and queue for processing"
)
async def upload_image_and_queue_job(
    file: UploadFile = File(...)
) -> JSONResponse:
    try:
        async with async_session_maker() as session:
            async with session.begin():
                # Generate UUID
                job_uuid = str(uuid.uuid4())

                # 1. UPLOAD IMAGE TO CLOUDINARY
                # Delegates logic to CloudinaryService (Static call)
                secure_url = CloudinaryService.upload_image(file.file, public_id=job_uuid)

                # 2. CREATE PENDING DB ENTRY
                # Delegates logic to ImageModelHandler (Static call)
                new_image = await ImageModelHandler.create_image_entry(
                    session=session,
                    status_val="pending", 
                    raw_url=secure_url
                )

                # 3. SEND MESSAGE TO SQS
                try:
                    # Construct message payload
                    message_body = {
                        "image_id": new_image.id,  # Database ID
                        "public_id": job_uuid,     # Cloudinary public ID
                        "raw_url": secure_url
                    }
                    
                    # Delegates logic to SQSService (Static call)
                    SQSService.send_job_to_queue(message_body)
                    
                except Exception as sqs_error:
                    # 4. HANDLE SQS FAILURE (COMPENSATION)
                    print(f"Orchestration error: {sqs_error}")
                    await ImageModelHandler.update_image_status(session, new_image.id, "sqs_failed")
                    # Do not re-raise, otherwise the session will rollback and lose the 'sqs_failed' status.
                    # We return a 500 response here. The session.begin() block will exit normally and commit.
                    return JSONResponse(
                         content={"ok": False, "message": "Job created but failed to queue processing."}, 
                         status_code=500
                    )

                # Prepare successful data
                # serialize SQLModel to dict and ensure datetimes are strings using jsonable_encoder
                data = jsonable_encoder(new_image.model_dump())

    except HTTPException as h:
        return JSONResponse(content={"ok": False, "message": h.detail}, status_code=h.status_code)
    except Exception as e:
        print(f"Error: {e}")
        return JSONResponse(content={"ok": False, "message": str(e)}, status_code=500)
        
    return JSONResponse(content={"ok": True, "data": data}, status_code=200)


@router.get(
    "/image/list",
    status_code=status.HTTP_200_OK,
    summary="Get all images"
)
async def image_list(status: str = None) -> JSONResponse:
    try:
        async with async_session_maker() as session:
            # We don't necessarily need session.begin() for reads, but it keeps consistency
            images = await ImageModelHandler.get_all_images(session, status)
            
            # Serialize list of objects
            data = jsonable_encoder(images)
            
    except Exception as e:
        print(f"Error fetching images: {e}")
        return JSONResponse(content={"ok": False, "message": str(e)}, status_code=500)
        
    return JSONResponse(content={"ok": True, "count": len(data), "data": data}, status_code=200)

@router.get(
    "/image/{image_id}",
    status_code=status.HTTP_200_OK,
    summary="Get specific image details"
)
async def get_image_details(image_id: int) -> JSONResponse:
    try:
        async with async_session_maker() as session:
            image = await ImageModelHandler.get_image_by_id(session, image_id)
            
            if not image:
                return JSONResponse(
                    content={"ok": False, "message": "Image not found"}, 
                    status_code=404
                )
                
            data = jsonable_encoder(image.model_dump())
            
    except Exception as e:
        print(f"Error fetching image: {e}")
        return JSONResponse(content={"ok": False, "message": str(e)}, status_code=500)
        
    return JSONResponse(content={"ok": True, "data": data}, status_code=200)


@router.patch(
    "/image/complete",
    summary="Mark image processing as complete and update URLs"
)
async def complete_image_processing(
    request: ImageCompletionRequest
) -> JSONResponse:
    try:
        async with async_session_maker() as session:
            async with session.begin():
                updated_image = await ImageModelHandler.mark_image_as_completed(
                    session,
                    request.image_id,
                    low_url=request.low_url,
                    medium_url=request.medium_url,
                    high_url=request.high_url
                )
                
                if not updated_image:
                    return JSONResponse(
                        content={"ok": False, "message": "Image not found"}, 
                        status_code=404
                    )
                
                data = jsonable_encoder(updated_image.model_dump())

    except Exception as e:
        print(f"Error completing image: {e}")
        return JSONResponse(content={"ok": False, "message": str(e)}, status_code=500)

    return JSONResponse(content={"ok": True, "data": data}, status_code=200)


@router.delete(
    "/image/{image_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete an image by ID"
)
async def delete_image(image_id: int) -> JSONResponse:
    """
    Delete an image record from the database by its ID.
    Note: This only deletes the database record, not the actual files from Cloudinary.
    """
    try:
        async with async_session_maker() as session:
            async with session.begin():
                # Check if image exists
                existing_image = await ImageModelHandler.get_image_by_id(session, image_id)

                if not existing_image:
                    return JSONResponse(
                        content={"ok": False, "message": "Image not found"},
                        status_code=404
                    )

                # Delete the image
                deleted = await ImageModelHandler.delete_image(session, image_id)

                if not deleted:
                    return JSONResponse(
                        content={"ok": False, "message": "Failed to delete image"},
                        status_code=500
                    )

    except Exception as e:
        print(f"Error deleting image: {e}")
        return JSONResponse(content={"ok": False, "message": str(e)}, status_code=500)

    return JSONResponse(
        content={"ok": True, "message": f"Image {image_id} deleted successfully"},
        status_code=200
    )


@router.delete(
    "/images",
    status_code=status.HTTP_200_OK,
    summary="Delete all images"
)
async def delete_all_images() -> JSONResponse:
    """
    Delete all image records from the database.
    WARNING: This is a destructive operation that cannot be undone.
    Use with extreme caution.
    """
    try:
        async with async_session_maker() as session:
            async with session.begin():
                # Delete all images
                deleted_count = await ImageModelHandler.delete_all_images(session)

                if deleted_count == -1:
                    return JSONResponse(
                        content={"ok": False, "message": "Failed to delete images"},
                        status_code=500
                    )

    except Exception as e:
        print(f"Error deleting all images: {e}")
        return JSONResponse(content={"ok": False, "message": str(e)}, status_code=500)

    return JSONResponse(
        content={
            "ok": True,
            "message": f"Successfully deleted {deleted_count} images",
            "deleted_count": deleted_count
        },
        status_code=200
    )