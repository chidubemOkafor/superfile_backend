from pydantic import BaseModel, Field, StrictStr, StrictInt
from typing import Annotated

PhoneNumber = Annotated[StrictStr, Field(pattern=r'^\+?[1-9]\d{7,14}$')]

class ValidatePhone(BaseModel):
    phone: PhoneNumber

class ValidateToken(BaseModel):
    phone: PhoneNumber
    vault_url: StrictStr
    code: StrictInt = Field(gt=0, description="must be greater that 0")

class ValidatePassword(BaseModel):
    phone: PhoneNumber
    password: StrictStr = Field(description="must be a string")
