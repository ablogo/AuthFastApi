"""User model and related validation utilities."""
from datetime import datetime
from typing import Annotated, List, Optional
from dataclasses import dataclass
from bson import ObjectId
from pydantic import BaseModel, BeforeValidator, Field, field_validator

from src.models.address_model import Address
from src.models.pydantic_objects import PyObjectId

def validate_email(value: str) -> str:
    """Normalize an email address by trimming whitespace and converting it to lowercase."""
    cleaned= value.strip().lower()
    if cleaned is False:
        raise ValueError("Email cannot be empty")
    return cleaned

def to_iso_format(value: datetime) -> str:
    """Convert a datetime to ISO 8601 format, or return None when no value is provided."""
    if value is not None:
        return value.isoformat()
    return value

@dataclass
class User(BaseModel):
    """Represent a user stored in the application database."""
    id: Optional[PyObjectId] = Field(default= None, validation_alias="_id")
    name: str
    last_name: Optional[str] = None
    email: Annotated[str, BeforeValidator(validate_email)]
    email_verified: bool = False
    password: str
    twofactor_enabled: bool = False
    roles: Optional[List[str]] = []
    address: Optional[List[Address]] = []
    issuer: Optional[str] = None
    online: bool = False
    disabled: bool = False
    created_at: datetime = datetime.now()
    updated_at: Optional[datetime] = None

    def dict(self, **args):
        """Serialize the model, converting ObjectId and datetime values to strings."""
        output = super().model_dump(**args)
        for k,o in output.items():
            if isinstance(o, ObjectId):
                output[k] = str(o)
            if isinstance(o, datetime):
                output[k] = o.isoformat()
        return output

    @field_validator("name", mode="before")
    @classmethod
    def capitalize(cls, value: str) -> str:
        """Capitalize the first character of a user's name."""
        return value.capitalize()
