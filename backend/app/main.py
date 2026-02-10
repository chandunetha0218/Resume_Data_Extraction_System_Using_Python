from fastapi import FastAPI, Depends, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
import shutil
import os
import zipfile
import uuid
import pandas as pd
from datetime import datetime

from . import models, database, extract

# Create database tables
models.Base.metadata.create_all(bind=database.engine)

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for now
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency
def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

UPLOAD_DIR = "uploaded_resumes"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def save_upload_file(upload_file: UploadFile, destination: str):
    try:
        with open(destination, "wb") as buffer:
            shutil.copyfileobj(upload_file.file, buffer)
    finally:
        upload_file.file.close()

def process_file_background(file_path: str, original_filename: str, db: Session):
    try:
        # Extract data
        data = extract.process_resume(file_path, original_filename)
        
        # Create DB record
        db_resume = models.Resume(
            serial_number=str(uuid.uuid4()),
            name=data.get("name", "NA"),
            contact_number=data.get("contact_number", "NA"),
            email_id=data.get("email_id", "NA"),
            experience=data.get("experience", "NA"),
            current_role=data.get("current_role", "NA"),
            current_company=data.get("current_company", "NA"),
            dob=data.get("dob", "NA"),
            filename=original_filename
        )
        db.add(db_resume)
        db.commit()
        db.refresh(db_resume)
    except Exception as e:
        print(f"Error processing {original_filename}: {e}")

@app.get("/resumes")
def get_resumes(skip: int = 0, limit: int = 2000, db: Session = Depends(get_db)):
    resumes = db.query(models.Resume).offset(skip).limit(limit).all()
    return resumes

# Helper for concurrent processing
def process_single_file(file_path, filename):
    # Create a new DB session for this thread
    db = database.SessionLocal()
    try:
        data_list = extract.process_resume(file_path, filename)
        for data in data_list:
            db_resume = models.Resume(
                serial_number=str(uuid.uuid4()),
                name=data.get("name", "NA"),
                contact_number=data.get("contact_number", "NA"),
                email_id=data.get("email_id", "NA"),
                experience=data.get("experience", "NA"),
                current_role=data.get("current_role", "NA"),
                current_company=data.get("current_company", "NA"),
                dob=data.get("dob", "NA"),
                filename=filename
            )
            db.add(db_resume)
        db.commit()
        return {"filename": filename, "status": "Processed"}
    except Exception as e:
        print(f"Error processing {filename}: {e}")
        return {"filename": filename, "status": "Failed"}
    finally:
        db.close()

# Background Task Function
def process_resumes_bulk_task(saved_files):
    import concurrent.futures
    print(f"Starting background processing for {len(saved_files)} files...")
    
    # Process files concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_file = {}
        
        for file_path, filename in saved_files:
            if filename.endswith(".zip"):
                 try:
                    with zipfile.ZipFile(file_path, 'r') as zip_ref:
                        # Extract to a temp unique folder to avoid collisions? 
                        # For now, keeping simple logic but ensuring thread safety in extraction might be needed.
                        # Actually zipfile.extractall is thread-safe on disk writing usually.
                        zip_ref.extractall(UPLOAD_DIR)
                        for extracted_file in zip_ref.namelist():
                            extracted_path = os.path.join(UPLOAD_DIR, extracted_file)
                            if os.path.isfile(extracted_path) and not extracted_file.startswith("__MACOSX"):
                                future = executor.submit(process_single_file, extracted_path, extracted_file)
                                future_to_file[future] = extracted_file
                 except Exception as e:
                     print(f"ZIP Error {filename}: {e}")
            else:
                future = executor.submit(process_single_file, file_path, filename)
                future_to_file[future] = filename
        
        # Wait for all to complete
        for future in concurrent.futures.as_completed(future_to_file):
            try:
                future.result()
            except Exception as e:
                print(f"Task Error: {e}")
    
    print("Background processing completed.")

@app.post("/upload")
async def upload_resumes(
    files: List[UploadFile] = File(...), 
    background_tasks: BackgroundTasks = None
):
    saved_files = []
    
    # First, save all files quickly
    for file in files:
        file_location = os.path.join(UPLOAD_DIR, file.filename)
        save_upload_file(file, file_location)
        saved_files.append((file_location, file.filename))
    
    # Trigger background processing
    background_tasks.add_task(process_resumes_bulk_task, saved_files)

    return {"message": "Upload accepted! Processing started in background.", "details": f"{len(saved_files)} files queued."}

@app.get("/download")
def download_excel(db: Session = Depends(get_db)):
    resumes = db.query(models.Resume).all()
    resumes = db.query(models.Resume).all()
    data = [
        {
            "Serial Number": i + 1,
            "Name": r.name.replace("Name:", "").replace("Name", "").strip(), 
            "Contact Number": r.contact_number,
            "Email ID": r.email_id,
            "Experience": r.experience,
            "Current Role": r.current_role,
            "Current Company": r.current_company,
            "Date of Birth": r.dob
        }
        for i, r in enumerate(resumes)
    ]
    df = pd.DataFrame(data)
    output_file = "extracted_resumes.xlsx"
    
    # Use XlsxWriter for formatting
    with pd.ExcelWriter(output_file, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Resumes')
        workbook = writer.book
        worksheet = writer.sheets['Resumes']
        
        # Add a header format
        header_format = workbook.add_format({
            'bold': True,
            'text_wrap': True,
            'valign': 'top',
            'fg_color': '#D7E4BC',
            'border': 1
        })
        
        # Write the column headers with the defined format
        for col_num, value in enumerate(df.columns.values):
            worksheet.write(0, col_num, value, header_format)
            
        # Auto-adjust column widths
        for i, col in enumerate(df.columns):
            # find length of column or header
            column_len = max(df[col].astype(str).map(len).max(), len(col)) + 2
            worksheet.set_column(i, i, column_len)

    from fastapi.responses import FileResponse
    return FileResponse(output_file, filename="extracted_resumes.xlsx")

@app.delete("/delete_all")
def delete_all_resumes(db: Session = Depends(get_db)):
    try:
        db.query(models.Resume).delete()
        db.commit()
        return {"message": "All data deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
