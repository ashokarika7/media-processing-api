import os
from cloudinary.uploader import upload
from fastapi import HTTPException, status

class CloudinaryService:

    @staticmethod
    def upload_image(file_stream, public_id: str) -> str:
        try:
            upload_result = upload(
                file_stream, 
                folder="image-processor", 
                public_id=public_id
            )
            return upload_result.get('secure_url')
            
        except Exception as e:
            print(f"Cloudinary upload failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
                detail="Cloudinary upload failed. Check credentials and network."
            )
