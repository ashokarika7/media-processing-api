import os
import json
import boto3
from fastapi import HTTPException, status

class SQSService:
    _sqs_client = None
    _queue_url = os.getenv("AWS_QUEUE_URL")
    _region_name = os.getenv("AWS_REGION", "us-east-1")

    @classmethod
    def _get_client(cls):
        if cls._sqs_client is None:
            try:
                cls._sqs_client = boto3.client("sqs", region_name=cls._region_name)
            except Exception as e:
                print(f"Failed to initialize SQS client: {e}")
                raise e
        return cls._sqs_client

    @staticmethod
    def send_job_to_queue(message_body: dict) -> dict:
        queue_url = SQSService._queue_url
        if not queue_url:
             raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
                detail="SQS_QUEUE_URL environment variable is not set."
            )

        try:
            payload = json.dumps(message_body)
            client = SQSService._get_client()
            response = client.send_message(
                QueueUrl=queue_url,
                MessageBody=payload
            )
            return response
            
        except Exception as e:
            print(f"SQS send failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to queue the task for processing."
            )
