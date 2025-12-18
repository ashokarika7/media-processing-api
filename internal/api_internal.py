import json
import os
from fastapi import APIRouter, status, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import AsyncGenerator
from pydantic import BaseModel
from typing import Optional

from database import async_session_maker
from models.image import Image
from model_handler.image_model_handler import ImageModelHandler
from service.sqs_service import SQSService
from cloudinary.utils import cloudinary_url

router = APIRouter(
    prefix="/internal",
    tags=["Internal Processing"]
)

class ProcessSQSMessageRequest(BaseModel):
    message_count: Optional[int] = 1

@router.post(
    "/process-sqs-messages",
    status_code=status.HTTP_200_OK,
    summary="Process SQS messages and update image URLs"
)
async def process_sqs_messages(request: ProcessSQSMessageRequest = None) -> JSONResponse:
    """
    Poll SQS for messages and process them to generate image variants and update database.
    This replaces the Lambda function functionality.
    """
    if request is None:
        request = ProcessSQSMessageRequest()

    processed_count = 0
    errors = []

    try:
        # Get SQS client
        sqs_client = SQSService._get_client()
        queue_url = SQSService._queue_url

        if not queue_url:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="SQS_QUEUE_URL environment variable is not set."
            )

        # Poll for messages
        response = sqs_client.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=min(request.message_count, 10),  # AWS limit is 10
            WaitTimeSeconds=10,  # Long polling
            VisibilityTimeout=30  # 30 seconds to process
        )

        messages = response.get('Messages', [])

        if not messages:
            return JSONResponse(
                content={
                    "ok": True,
                    "message": "No messages in queue",
                    "processed_count": 0
                },
                status_code=200
            )

        async with async_session_maker() as session:
            async with session.begin():
                for message in messages:
                    try:
                        # Debug: Print message structure
                        print(f"Raw message structure: {message}")

                        # Parse SQS message - try different possible keys
                        message_body = message.get('Body') or message.get('body')
                        if not message_body:
                            raise ValueError(f"No 'Body' or 'body' key found in message: {message}")

                        # If message_body is a string, parse it as JSON
                        if isinstance(message_body, str):
                            body = json.loads(message_body)
                        else:
                            # If it's already a dict, use it directly
                            body = message_body

                        image_id = body.get('image_id')
                        public_id = body.get('public_id')
                        raw_url = body.get('raw_url')

                        # Extract original image format from raw_url
                        # Cloudinary URLs typically end with .jpg, .png, .webp, etc.
                        import os
                        original_filename = os.path.basename(raw_url)
                        original_format = os.path.splitext(original_filename)[1].lower()
                        if not original_format:
                            original_format = '.jpg'  # Default fallback

                        print(f"Processing image_id: {image_id}, public_id: {public_id}")

                        if not image_id or not public_id:
                            print(f"Missing data in message: {body}")
                            errors.append(f"Invalid message format: {body}")
                            continue

                        # Generate Cloudinary URLs for different sizes with optimizations
                        # Use full public_id with folder path
                        full_public_id = f"image-processor/{public_id}"

                        # Create URLs with f_auto and q_auto but no format parameter to avoid .auto extension
                        low_url, _ = cloudinary_url(full_public_id, width=300, crop="scale", quality="auto", fetch_format="auto")
                        medium_url, _ = cloudinary_url(full_public_id, width=800, crop="scale", quality="auto", fetch_format="auto")
                        high_url, _ = cloudinary_url(full_public_id, width=1200, crop="scale", quality="auto", fetch_format="auto")

                        # Remove .auto extension if present and replace with original format
                        low_url = low_url.replace('.auto', original_format)
                        medium_url = medium_url.replace('.auto', original_format)
                        high_url = high_url.replace('.auto', original_format)

                        # Update the image record in database
                        updated_image = await ImageModelHandler.mark_image_as_completed(
                            session,
                            image_id,
                            low_url=low_url,
                            medium_url=medium_url,
                            high_url=high_url
                        )

                        if not updated_image:
                            errors.append(f"Image not found: {image_id}")
                            continue

                        # Delete the processed message from SQS
                        sqs_client.delete_message(
                            QueueUrl=queue_url,
                            ReceiptHandle=message['ReceiptHandle']
                        )

                        processed_count += 1
                        print(f"Successfully processed image_id {image_id}")

                    except Exception as e:
                        print(f"Error processing individual message: {e}")
                        errors.append(f"Message processing error: {str(e)}")
                        continue

    except Exception as e:
        print(f"Error in SQS processing: {e}")
        return JSONResponse(
            content={
                "ok": False,
                "message": f"SQS processing failed: {str(e)}",
                "processed_count": processed_count,
                "errors": errors
            },
            status_code=500
        )

    return JSONResponse(
        content={
            "ok": True,
            "message": f"Processed {processed_count} messages successfully",
            "processed_count": processed_count,
            "errors": errors
        },
        status_code=200
    )

@router.get(
    "/sqs-status",
    status_code=status.HTTP_200_OK,
    summary="Check SQS queue status"
)
async def get_sqs_status() -> JSONResponse:
    """Check the approximate number of messages in the SQS queue."""
    try:
        sqs_client = SQSService._get_client()
        queue_url = SQSService._queue_url

        if not queue_url:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="SQS_QUEUE_URL environment variable is not set."
            )

        # Get queue attributes
        response = sqs_client.get_queue_attributes(
            QueueUrl=queue_url,
            AttributeNames=['ApproximateNumberOfMessages']
        )

        message_count = int(response['Attributes']['ApproximateNumberOfMessages'])

        return JSONResponse(
            content={
                "ok": True,
                "queue_url": queue_url,
                "approximate_message_count": message_count
            },
            status_code=200
        )

    except Exception as e:
        return JSONResponse(
            content={
                "ok": False,
                "message": f"Failed to get queue status: {str(e)}"
            },
            status_code=500
        )
