import uuid
from typing import Optional, Sequence
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.base import BaseRepository
from app.models.chat import AIConversation, ChatMessage

class ChatRepository(BaseRepository[AIConversation]):
    def __init__(self, session: AsyncSession):
        super().__init__(AIConversation, session)

    async def get_with_messages(self, conversation_id: uuid.UUID) -> Optional[AIConversation]:
        stmt = (
            select(AIConversation)
            .where(AIConversation.id == conversation_id)
            .options(selectinload(AIConversation.messages))
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_by_workspace(self, workspace_id: uuid.UUID) -> Sequence[AIConversation]:
        stmt = (
            select(AIConversation)
            .where(AIConversation.workspace_id == workspace_id)
            .order_by(AIConversation.updated_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def add_message(self, message: ChatMessage) -> ChatMessage:
        self.session.add(message)
        await self.session.flush()
        return message
