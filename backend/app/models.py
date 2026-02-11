from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime
from .database import Base

class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)
    serial_number = Column(String, unique=True, index=True)
    name = Column(String, default="NA", index=True)  # Index for duplicate checking
    contact_number = Column(String, default="NA", index=True)  # Index for duplicate checking
    email_id = Column(String, default="NA", index=True)  # Index for duplicate checking
    experience = Column(String, default="NA")
    current_role = Column(String, default="NA")
    current_company = Column(String, default="NA")
    dob = Column(String, default="NA")
    filename = Column(String)
    file_path = Column(String)
    upload_date = Column(DateTime, default=datetime.utcnow)
