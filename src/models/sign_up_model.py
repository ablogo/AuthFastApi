"""Pydantic model for user sign-up requests."""
from pydantic import BaseModel
from dataclasses import dataclass

@dataclass
class SignUp(BaseModel):
    name: str
    email: str
    password: str
