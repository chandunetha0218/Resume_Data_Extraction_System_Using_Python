import os
import re
import pdfplumber
import docx
import pandas as pd
from datetime import datetime

# Regex patterns for extraction
EMAIL_REGEX = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
PHONE_REGEX = r'(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}'

def extract_text_from_pdf(file_path):
    text = ""
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text += page.extract_text() or ""
    except Exception as e:
        print(f"Error reading PDF {file_path}: {e}")
    return text

def extract_text_from_docx(file_path):
    text = ""
    try:
        doc = docx.Document(file_path)
        for para in doc.paragraphs:
            text += para.text + "\n"
    except Exception as e:
        print(f"Error reading DOCX {file_path}: {e}")
    return text

# Load Spacy Model (Global)
try:
    import spacy
    nlp = spacy.load("en_core_web_sm")
except Exception as e:
    print(f"Warning: Spacy model not found. Using regex fallback. Error: {e}")
    nlp = None

def extract_details(text, filename):
    # Default values
    details = {
        "name": "NA",
        "email_id": "NA",
        "contact_number": "NA",
        "experience": "NA",
        "current_role": "NA",
        "current_company": "NA",
        "dob": "NA",
        "filename": filename
    }
    
    if not text:
        return details

    # 1. Extract Email
    email_match = re.search(EMAIL_REGEX, text)
    if email_match:
        details["email_id"] = email_match.group(0)

    # 2. Extract Phone
    phone_match = re.search(PHONE_REGEX, text)
    if phone_match:
        details["contact_number"] = phone_match.group(0)

    # 3. Extract Name
    # Strategy: Use Spacy if available, otherwise heuristic
    if nlp:
        doc = nlp(text[:1000]) # Limit to first 1000 chars for name
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                # Filter out obvious non-names
                if len(ent.text) > 3 and "\n" not in ent.text and "resume" not in ent.text.lower():
                    details["name"] = ent.text.strip()
                    break
    
    # Fallback Name (First non-empty line)
    if details["name"] == "NA" or "resume" in details["name"].lower():
         lines = [line.strip() for line in text.split('\n') if line.strip()]
         if lines:
             # Basic cleanup
             candidate = lines[0]
             candidate = re.sub(r"(?i)^(name|candidate|resume of|cv)[:\s-]*", "", candidate).strip()
             if candidate:
                 details["name"] = candidate

    # 4. Extract Experience
    # Regex for "X Years" or "X.Y Years"
    exp_match = re.search(r'(\d+(\.\d+)?)\s*(?:\+|plus)?\s*(?:years?|yrs?)', text, re.IGNORECASE)
    if exp_match:
        details["experience"] = f"{exp_match.group(1)} Years"

    # 5. Extract Role
    # Regex Pattern
    role_pattern = r"(?i)(?:current\s+)?(?:role|position|designation|title)\s*[:\-]?\s*([a-zA-Z\s]+)"
    role_match = re.search(role_pattern, text)
    if role_match:
         details["current_role"] = role_match.group(1).strip().split('\n')[0]
    else:
        # Keywords
        JOB_TITLES = [
            "Software Engineer", "Developer", "Manager", "Analyst", "Consultant", 
            "Designer", "Architect", "Lead", "Specialist", "Administrator", 
            "Director", "VP", "Intern", "Data Scientist", "Tester", "QA", "HR",
            "Accountant", "Executive", "Officer"
        ]
        for title in JOB_TITLES:
            if re.search(r"\b" + re.escape(title) + r"\b", text, re.IGNORECASE):
                details["current_role"] = title
                break

    # 6. Extract Company
    # Regex Pattern
    company_pattern = r"(?i)(?:current\s+)?(?:company|employer|organization|working at)\s*[:\-]?\s*([a-zA-Z0-9\s\.,]+)"
    company_match = re.search(company_pattern, text)
    if company_match:
        details["current_company"] = company_match.group(1).strip().split('\n')[0]
    elif nlp:
        # Spacy ORG detection
        doc = nlp(text)
        for ent in doc.ents:
            if ent.label_ == "ORG" and len(ent.text) > 2:
                # Heuristic: Companies often appear after "at", "for"
                # But simple ORG detection is a good fallback
                if ent.text.lower() not in ["resume", "cv", "project", "university", "college", "school"]:
                     details["current_company"] = ent.text.strip()
                     # If we found an ORG near a keyword like "at" or "works", it's better.
                     # For now, taking the first valid ORG might be too aggressive, 
                     # so let's check context or prioritize regex. 
                     # Actually, Spacy often tags "University" as ORG.
                     break

    # 7. Extract DOB
    # Patterns: DD/MM/YYYY, DD-MM-YYYY, YYYY-MM-DD
    dob_match = re.search(r'(\d{2}[-./]\d{2}[-./]\d{4}|\d{4}[-./]\d{2}[-./]\d{2})', text)
    if dob_match:
        details["dob"] = dob_match.group(1)

    return details

def extract_data_from_excel(file_path):
    extracted_data = []
    try:
        # Read Excel, treating all columns as object/string initially to avoid nan float issues
        df = pd.read_excel(file_path, dtype=str)
        
        # specific cleaning function
        def clean_val(val):
            if pd.isna(val) or val == 'nan' or val == 'None':
                return "NA"
            return str(val).strip()

        # Map user columns to our standard fields
        # structure: {standard_field: [potential_keywords]}
        mappings = {
            "name": ["name", "candidate", "employee", "applicant", "full_name"],
            "email_id": ["email", "e-mail", "mail_id", "mail"],
            "contact_number": ["contact", "phone", "mobile", "cell", "number", "tel", "no."],
            "experience": ["experience", "exp", "total_exp", "years", "yrs"],
            "current_role": ["role", "designation", "position", "title", "job", "current_designation"],
            "current_company": ["company", "organization", "org", "employer", "current_company", "current_employer"],
            "dob": ["dob", "date_of_birth", "birth"]
        }

        # Normalize df columns for matching
        df_cols = {col: str(col).lower().strip().replace(" ", "_").replace(".", "") for col in df.columns}

        for _, row in df.iterrows():
            details = {
                "name": "NA",
                "email_id": "NA",
                "contact_number": "NA",
                "experience": "NA",
                "current_role": "NA",
                "current_company": "NA",
                "dob": "NA",
                "filename": os.path.basename(file_path)
            }

            for col_original, col_norm in df_cols.items():
                val = clean_val(row[col_original])
                if val == "NA":
                    continue

                # check which standard field this column maps to
                matched_field = None
                
                # Check Name
                if any(k in col_norm for k in mappings["name"]) and "company" not in col_norm and "file" not in col_norm:
                     if details["name"] == "NA": details["name"] = val
                
                # Check Email
                elif any(k in col_norm for k in mappings["email_id"]):
                     if details["email_id"] == "NA": details["email_id"] = val
                     
                # Check Phone
                elif any(k in col_norm for k in mappings["contact_number"]):
                     if details["contact_number"] == "NA": details["contact_number"] = val

                # Check Experience
                elif any(k in col_norm for k in mappings["experience"]):
                     if details["experience"] == "NA": details["experience"] = val
                
                # Check Role
                elif any(k in col_norm for k in mappings["current_role"]):
                     if details["current_role"] == "NA": details["current_role"] = val

                # Check Company
                elif any(k in col_norm for k in mappings["current_company"]):
                     if details["current_company"] == "NA": details["current_company"] = val
                
                # Check DOB
                elif any(k in col_norm for k in mappings["dob"]):
                     if details["dob"] == "NA": details["dob"] = val
            
            extracted_data.append(details)
            
    except Exception as e:
        print(f"Error reading Excel {file_path}: {e}")
        
    return extracted_data

def process_resume(file_path, original_filename):
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext in [".xlsx", ".xls"]:
        return extract_data_from_excel(file_path)
    
    if ext == ".pdf":
        try:
            potential_resumes = []
            full_text = ""
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    page_text = page.extract_text() or ""
                    full_text += page_text + "\n"
                    
                    # Try extracting from this single page
                    # logic: if a page has an email or phone, it's likely a distinct resume (or start of one)
                    # We use a suffix for the filename to indicate page number if split
                    details = extract_details(page_text, f"{original_filename}_page_{i+1}")
                    
                    # Heuristic: If it has (Email OR Phone), count it as a resume
                    if details["email_id"] != "NA" or details["contact_number"] != "NA":
                        potential_resumes.append(details)
            
            # If we found multiple candidates (more than 1 page with contact info), return list
            # logic: A 2-page resume mainly has contact info on page 1. 2 separate resumes have it on page 1 & 2.
            if len(potential_resumes) > 1:
                return potential_resumes
            
            # Fallback: It's a single multi-page resume
            return [extract_details(full_text, original_filename)]
            
        except Exception as e:
            print(f"Error processing PDF {file_path}: {e}")
            return [extract_details("", original_filename)]

    text = ""
    if ext == ".docx":
        text = extract_text_from_docx(file_path)
    elif ext == ".txt":
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
        except:
            pass
    
    return [extract_details(text, original_filename)]
