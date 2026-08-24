from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime

class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    name: str
    email: str

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    sender: str
    message: str
    timestamp: datetime

    class Config:
        from_attributes = True

class CareerRecommendResponse(BaseModel):
    recommended_role: str
    match_percentage: int
    missing_skills: List[str]
    learning_path: List[str]
    roadmap: str

    class Config:
        from_attributes = True

class ResumeUploadResponse(BaseModel):
    ats_score: int
    words: int
    skills_extracted: List[str]
    career_recommendation: CareerRecommendResponse

    class Config:
        from_attributes = True
