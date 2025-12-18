from sqlalchemy.ext.asyncio import AsyncSession
from models.image import Image
from fastapi import HTTPException, status
from sqlalchemy import select, delete

class ImageModelHandler:
    
    @staticmethod
    async def create_image_entry(session: AsyncSession, status_val: str, raw_url: str = None) -> Image:
        """
        Creates a new image entry in the database.
        """
        new_image = Image(
            status=status_val,
            raw_url=raw_url
        )
        session.add(new_image)
        await session.flush()
        await session.refresh(new_image)
        return new_image


    @staticmethod
    async def update_image_status(session: AsyncSession, image_id: int, status_val: str) -> Image:
        statement = select(Image).where(Image.id == image_id)
        results = await session.execute(statement)
        image = results.scalar_one_or_none()
        
        if image:
            image.status = status_val
            session.add(image)
            return image
        return None

    @staticmethod
    async def get_all_images(session: AsyncSession, status: str = None):
        """
        Retrieves all image entries from the database, optionally filtered by status.
        """
        statement = select(Image)
        if status:
            statement = statement.filter(Image.status == status)
            
        results = await session.execute(statement)
        return results.scalars().all()

    @staticmethod
    async def get_image_by_id(session: AsyncSession, image_id: int) -> Image:
        """
        Retrieves a single image by its ID.
        """
        query = select(Image).where(Image.id == image_id)
        results = await session.execute(query)
        return results.scalars().first()

    @staticmethod
    async def mark_image_as_completed(
        session: AsyncSession, 
        image_id: int, 
        low_url: str, 
        medium_url: str, 
        high_url: str
    ) -> Image:
        """
        Updates the image record with processed URLs and sets status to completed.
        """
        image = await ImageModelHandler.get_image_by_id(session, image_id)
        if image:
            image.low_url = low_url
            image.medium_url = medium_url
            image.high_url = high_url
            image.status = "completed"
            session.add(image)
            return image
        return None

    @staticmethod
    async def delete_image(session: AsyncSession, image_id: int) -> bool:
        """
        Deletes an image record from the database by its ID.
        Returns True if deletion was successful, False otherwise.
        """
        try:
            # First check if image exists
            image = await ImageModelHandler.get_image_by_id(session, image_id)
            if not image:
                return False

            # Delete the image
            delete_stmt = delete(Image).where(Image.id == image_id)
            await session.execute(delete_stmt)
            return True
        except Exception as e:
            print(f"Error deleting image {image_id}: {e}")
            return False

    @staticmethod
    async def delete_all_images(session: AsyncSession) -> int:
        """
        Deletes all image records from the database.
        Returns the number of images deleted.
        """
        try:
            # Count images before deletion
            count_query = select(Image)
            result = await session.execute(count_query)
            images_before = len(result.scalars().all())

            if images_before == 0:
                return 0

            # Delete all images
            delete_stmt = delete(Image)
            await session.execute(delete_stmt)

            return images_before
        except Exception as e:
            print(f"Error deleting all images: {e}")
            return -1  # Return -1 to indicate error
