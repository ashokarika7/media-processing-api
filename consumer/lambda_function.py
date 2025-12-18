import json
import os
import requests
from cloudinary.utils import cloudinary_url

# Environment Variables needed:
# API_ENDPOINT: The full URL to your API complete endpoint (e.g. https://your-api.com/api/v1/image/complete)
# CLOUDINARY_URL: Your Cloudinary config string (automatically picked up by SDK)

def lambda_handler(event, context):
    api_endpoint = os.environ.get('API_ENDPOINT')
    if not api_endpoint:
        raise ValueError("API_ENDPOINT environment variable is missing")

    for record in event['Records']:
        try:
            # 1. Parse SQS Message
            body = json.loads(record['body'])
            image_id = body.get('image_id')
            public_id = body.get('public_id')
            
            print(f"Processing image_id: {image_id}, public_id: {public_id}")

            if not image_id or not public_id:
                print("Missing data in message.")
                continue

            # 2. Generate Cloudinary URLs
            low_url, _ = cloudinary_url(public_id, width=300, crop="scale", format="jpg")
            medium_url, _ = cloudinary_url(public_id, width=800, crop="scale", format="jpg")
            high_url, _ = cloudinary_url(public_id, width=1200, crop="scale", format="jpg")

            # 3. Call Backend API to Complete Job
            payload = {
                "image_id": image_id,
                "low_url": low_url,
                "medium_url": medium_url,
                "high_url": high_url
            }
            
            # Using PATCH request as defined in API
            response = requests.patch(api_endpoint, json=payload)
            
            if response.status_code == 200:
                print(f"Successfully completed image_id {image_id}")
            else:
                print(f"Failed to complete image_id {image_id}. Status: {response.status_code}, Response: {response.text}")
                # Raising exception triggers SQS retry
                raise Exception(f"API call failed: {response.text}")
            
        except Exception as e:
            print(f"Error processing record: {e}")
            raise e

    return {
        'statusCode': 200,
        'body': json.dumps('Processing complete')
    }
