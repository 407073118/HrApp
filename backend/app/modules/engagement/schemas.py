"""内容已读回执Schema。"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

ContentResourceType = Literal["brief", "report", "timeline", "document"]


class ContentReadReceiptRead(BaseModel):
    """已读回执响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    resource_type: ContentResourceType
    resource_id: UUID
    read_at: datetime
