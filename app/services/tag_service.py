from typing import List, Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.tag import Tag

class TagService:
    @staticmethod
    async def list_all(session: AsyncSession) -> Sequence[Tag]:
        result = await session.execute(select(Tag).order_by(Tag.name.asc()))
        return result.scalars().all()

    @staticmethod
    def parse_names(raw_tags: str | List[str] | None) -> List[str]:
        """Comma/newline separated string or list -> unique, stripped names in input order."""
        if not raw_tags:
            return []
        tag_names: List[str] = []
        if isinstance(raw_tags, str):
            # Split by comma or whitespace if comma not present
            raw_parts = [t.strip() for t in raw_tags.replace("\n", ",").split(",")]
            for part in raw_parts:
                part = part.strip()
                if part and part not in tag_names:
                    tag_names.append(part)
        else:
            for item in raw_tags:
                part = str(item).strip()
                if part and part not in tag_names:
                    tag_names.append(part)
        return tag_names

    @staticmethod
    async def get_or_create_tags(session: AsyncSession, raw_tags: str | List[str] | None) -> List[Tag]:
        tag_names = TagService.parse_names(raw_tags)
        if not tag_names:
            return []

        # Find existing tags
        result = await session.execute(select(Tag).where(Tag.name.in_(tag_names)))
        existing_tags = {tag.name: tag for tag in result.scalars().all()}
        
        tags: List[Tag] = []
        for name in tag_names:
            if name in existing_tags:
                tags.append(existing_tags[name])
            else:
                new_tag = Tag(name=name)
                session.add(new_tag)
                tags.append(new_tag)
        
        return tags
