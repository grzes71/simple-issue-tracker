import os
import uuid
import mimetypes
import io
from pathlib import Path
from typing import Tuple, Optional
from PIL import Image, ImageOps
from app.core.config import settings

FORBIDDEN_EXTENSIONS = {
    ".exe", ".bat", ".cmd", ".sh", ".php", ".py", ".pl", ".cgi",
    ".js", ".vbs", ".msi", ".jar", ".ps1", ".com", ".pif", ".scr",
    ".htm", ".html", ".dll", ".so", ".dylib", ".bin"
}

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}

# Content types that browsers can safely render inline from our origin.
# Anything else (HTML, SVG, XML, ...) could execute scripts and is always served as a download.
INLINE_SAFE_CONTENT_TYPES = {
    "image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp",
    "application/pdf", "text/plain",
}

class StorageException(Exception):
    pass

class StorageService:
    @staticmethod
    def get_upload_dir() -> Path:
        upload_path = Path(settings.UPLOAD_DIR).resolve()
        upload_path.mkdir(parents=True, exist_ok=True)
        return upload_path

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        # Extract base name to remove any path traversal characters
        clean = Path(filename).name.strip()
        # Remove null bytes or control characters
        clean = "".join(c for c in clean if c.isprintable() and c not in '<>:"/\\|?*\0')
        return clean or "attachment"

    @staticmethod
    def is_inline_safe(content_type: Optional[str]) -> bool:
        return (content_type or "").split(";")[0].strip().lower() in INLINE_SAFE_CONTENT_TYPES

    @staticmethod
    def get_absolute_path(relative_path: str) -> Path:
        upload_dir = StorageService.get_upload_dir()
        resolved_path = (upload_dir / relative_path).resolve()
        # Path traversal guard
        if not resolved_path.is_relative_to(upload_dir):
            raise StorageException("Nieprawidłowa ścieżka pliku (path traversal attempt).")
        return resolved_path

    @classmethod
    async def save_file(
        cls,
        filename: str,
        content: bytes,
        content_type: Optional[str] = None
    ) -> Tuple[str, str, int, bool, Optional[str], str]:
        """
        Validates and stores a file in the filesystem.
        Returns:
            (original_filename, stored_rel_path, file_size, is_image, thumbnail_rel_path, detected_content_type)
        """
        clean_filename = cls.sanitize_filename(filename)
        file_size = len(content)

        # 1. Size limit check
        if file_size > settings.MAX_UPLOAD_SIZE:
            max_mb = settings.MAX_UPLOAD_SIZE / (1024 * 1024)
            raise StorageException(
                f"Plik '{clean_filename}' ({file_size / (1024 * 1024):.1f} MB) przekracza limit {max_mb:.1f} MB."
            )

        if file_size == 0:
            raise StorageException(f"Plik '{clean_filename}' jest pusty.")

        # 2. Extension validation
        ext = Path(clean_filename).suffix.lower()
        if ext in FORBIDDEN_EXTENSIONS:
            raise StorageException(f"Niedozwolony typ pliku '{ext}' dla pliku '{clean_filename}'.")

        # 3. MIME type detection: derived from the extension only. The client-sent
        # content type is untrusted (e.g. "text/html" for a .txt file) and is ignored.
        detected_content_type = mimetypes.guess_type(clean_filename)[0] or "application/octet-stream"

        # 4. Generate partitioned storage path: e.g. f7/2a/f72a9c81b3d4...
        unique_token = uuid.uuid4().hex
        dir_l1 = unique_token[:2]
        dir_l2 = unique_token[2:4]
        
        upload_dir = cls.get_upload_dir()
        target_dir = upload_dir / dir_l1 / dir_l2
        target_dir.mkdir(parents=True, exist_ok=True)

        stored_filename = f"{unique_token}{ext or '.bin'}"
        rel_storage_path = f"{dir_l1}/{dir_l2}/{stored_filename}"
        full_storage_path = target_dir / stored_filename

        # Write original file safely
        with open(full_storage_path, "wb") as f:
            f.write(content)

        # 5. Image check & Thumbnail generation
        is_image = False
        rel_thumb_path: Optional[str] = None

        if ext in IMAGE_EXTENSIONS:
            try:
                img = Image.open(io.BytesIO(content))
                img.verify() # Verify structure

                # Re-open for thumbnail processing (verify leaves file in unreadable state)
                img = Image.open(io.BytesIO(content))
                is_image = True
                
                # Auto-orient based on EXIF tag if present
                img = ImageOps.exif_transpose(img)

                # Thumbnail dimensions
                max_size = settings.THUMBNAIL_MAX_SIZE
                img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

                thumb_filename = f"{unique_token}_thumb.webp"
                rel_thumb_path = f"{dir_l1}/{dir_l2}/{thumb_filename}"
                full_thumb_path = target_dir / thumb_filename

                # Save as WebP
                if img.mode in ("RGBA", "LA", "P"):
                    img.save(full_thumb_path, "WEBP", quality=85)
                else:
                    rgb_img = img.convert("RGB")
                    rgb_img.save(full_thumb_path, "WEBP", quality=85)

            except Exception:
                # Not a valid image despite extension/content_type
                is_image = False
                rel_thumb_path = None

        return (
            clean_filename,
            rel_storage_path,
            file_size,
            is_image,
            rel_thumb_path,
            detected_content_type
        )

    @classmethod
    def delete_file(cls, relative_path: Optional[str]) -> None:
        """Safely removes a file from the upload directory."""
        if not relative_path:
            return
        try:
            full_path = cls.get_absolute_path(relative_path)
            if full_path.exists() and full_path.is_file():
                full_path.unlink()
        except Exception:
            pass
