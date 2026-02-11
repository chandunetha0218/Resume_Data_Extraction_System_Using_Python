import os
import re
import pdfplumber
import docx
import pandas as pd
from datetime import datetime
import json
import base64
from io import BytesIO

# Additional imports for scanned PDFs
try:
    from pdf2image import convert_from_path
    from PIL import Image
    PDF_TO_IMAGE_AVAILABLE = True
except:
    PDF_TO_IMAGE_AVAILABLE = False
    print("⚠️  pdf2image not available - scanned PDFs may not work")

# spaCy for NER (name extraction)
try:
    import spacy
    nlp = spacy.load("en_core_web_sm")
    SPACY_AVAILABLE = True
    print("✅ spaCy NER loaded for intelligent name extraction")
except:
    SPACY_AVAILABLE = False
    print("⚠️  spaCy not available - using basic name extraction")

# Groq AI Client
try:
    from groq import Groq
    from dotenv import load_dotenv
    
    load_dotenv()
    groq_api_key = os.getenv("GROQ_API_KEY")
    
    if groq_api_key and groq_api_key != "your_groq_api_key_here":
        groq_client = Groq(api_key=groq_api_key)
        print("✅ Groq AI initialized!")
    else:
        groq_client = None
        print("⚠️  Set GROQ_API_KEY in .env - Get from https://console.groq.com/keys")
except Exception as e:
    groq_client = None
    print(f"⚠️  Groq failed: {e}")

# Regex patterns
EMAIL_REGEX = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
PHONE_REGEX = r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'

# Valid resume file extensions
RESUME_EXTENSIONS = {'.pdf', '.docx', '.doc', '.txt', '.xlsx', '.xls', '.jpg', '.jpeg', '.png'}

def is_resume_file(filename):
    """Check if file is a valid resume format."""
    ext = os.path.splitext(filename.lower())[1]
    
    # Skip system files and non-resume files
    skip_patterns = ['__MACOSX', '.DS_Store', 'Thumbs.db', 'desktop.ini']
    if any(pattern in filename for pattern in skip_patterns):
        return False
    
    return ext in RESUME_EXTENSIONS

def extract_from_image(image_path, filename):
    """Extract resume data from image files using Groq Vision API."""
    if not groq_client:
        return None
    
    try:
        # Read and encode image
        with open(image_path, "rb") as image_file:
            image_data = base64.b64encode(image_file.read()).decode('utf-8')
        
        # Determine image type
        ext = os.path.splitext(image_path)[1].lower()
        image_type = "image/jpeg" if ext in ['.jpg', '.jpeg'] else "image/png"
        
        prompt = """Extract from this resume image:
1. experience: 
   - FIRST: Calculate from work dates (e.g., "2020-2024" = "4 Years")
   - SECOND: If no dates, use mentioned experience (e.g., "5 years experience" = "5 Years")
   - Format: "X Years"
2. current_role: MOST RECENT job title
3. current_company: MOST RECENT employer
4. name, email_id, contact_number: Search thoroughly
5. dob: If mentioned, else "NA"

Be aggressive. Only "NA" if truly not found.

Return JSON: {{"name": "...", "email_id": "...", "contact_number": "...", "experience": "X Years", "current_role": "...", "current_company": "...", "dob": "..."}}"""

        response = groq_client.chat.completions.create(
            model="llama-3.2-90b-vision-preview",  # Vision model
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{image_type};base64,{image_data}"
                            }
                        }
                    ]
                }
            ],
            temperature=0.1,
            max_tokens=500
        )
        
        result_text = response.choices[0].message.content.strip()
        
        # Extract JSON
        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group())
            data["filename"] = filename
            
            # Ensure all fields exist
            required_fields = ["name", "email_id", "contact_number", "experience", 
                             "current_role", "current_company", "dob"]
            for field in required_fields:
                if field not in data or not data[field]:
                    data[field] = "NA"
            
            print(f"✅ Groq Vision extracted from image: {data.get('name', 'NA')}")
            return data
            
    except Exception as e:
        print(f"Image extraction error for {filename}: {e}")
    
    return None

def is_scanned_pdf(text):
    """Check if PDF is scanned (has very little text)."""
    if not text or len(text.strip()) < 50:
        return True
    # If text is mostly gibberish or has very few words
    words = text.split()
    if len(words) < 20:
        return True
    return False

def extract_from_scanned_pdf(pdf_path, filename):
    """Convert scanned PDF to image and extract using Groq Vision."""
    if not groq_client or not PDF_TO_IMAGE_AVAILABLE:
        return None
    
    try:
        print(f"📄 Detected scanned PDF: {filename}, converting to image...")
        
        # Convert first page to image
        images = convert_from_path(pdf_path, first_page=1, last_page=1, dpi=200)
        
        if not images:
            return None
        
        # Convert PIL Image to base64
        img = images[0]
        buffered = BytesIO()
        img.save(buffered, format="JPEG")
        image_data = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        # Use Groq Vision
        prompt = """Extract from this scanned resume PDF:
1. experience:
   - FIRST: Calculate from work dates (e.g., "2020-2024" = "4 Years")
   - SECOND: If no dates, use mentioned experience (e.g., "5 years experience" = "5 Years")
   - Format: "X Years"
2. current_role: MOST RECENT job title
3. current_company: MOST RECENT employer
4. name, email_id, contact_number: Search entire document
5. dob: If mentioned, else "NA"

Be aggressive. Only "NA" if truly not found.

Return JSON: {{"name": "...", "email_id": "...", "contact_number": "...", "experience": "X Years", "current_role": "...", "current_company": "...", "dob": "..."}}"""

        response = groq_client.chat.completions.create(
            model="llama-3.2-90b-vision-preview",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_data}"
                            }
                        }
                    ]
                }
            ],
            temperature=0.1,
            max_tokens=500
        )
        
        result_text = response.choices[0].message.content.strip()
        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
        
        if json_match:
            data = json.loads(json_match.group())
            data["filename"] = filename
            
            required_fields = ["name", "email_id", "contact_number", "experience", 
                             "current_role", "current_company", "dob"]
            for field in required_fields:
                if field not in data or not data[field]:
                    data[field] = "NA"
            
            print(f"✅ Groq Vision extracted from scanned PDF: {data.get('name', 'NA')}")
            return data
            
    except Exception as e:
        print(f"Scanned PDF extraction error for {filename}: {e}")
    
    return None

def extract_with_groq(text, filename):
    """Use Groq AI to extract resume details with high accuracy."""
    # TEMPORARY: Force local extraction to avoid timeouts
    # if not groq_client:
    return None
    
    max_retries = 3
    retry_delay = 3  # seconds
    
    for attempt in range(max_retries):
        try:
            # More explicit, example-driven prompt
            prompt = f"""Analyze this resume carefully and extract the following information. Return ONLY a valid JSON object.

EXTRACTION RULES WITH EXAMPLES:

1. **experience** (CRITICAL - DO NOT return "NA" unless truly absent):
   - Look for work history sections with dates
   - Calculate TOTAL years across ALL jobs
   - Examples:
     * "Software Engineer at Google (2020-2024)" + "Developer at Microsoft (2018-2020)" = "6 Years"
     * "Jan 2019 - Present" (current year 2026) = "7 Years"
     * "5 years of experience in marketing" = "5 Years"
     * "3+ years in sales" = "3 Years"
   - If you find ANY experience info, use it. Format: "X Years" or "X.Y Years"

2. **current_role** (CRITICAL - DO NOT return "NA" unless truly absent):
   - Find the MOST RECENT job title (latest dates or first in work history)
   - Examples: "Senior Software Engineer", "Marketing Manager", "Sales Executive", "Data Analyst"
   - If multiple roles, pick the one with most recent dates
   - If no dates, pick the first role mentioned

3. **current_company** (CRITICAL - DO NOT return "NA" unless truly absent):
   - Find the MOST RECENT company (should match current_role)
   - Examples: "Google", "Microsoft", "ABC Corp", "XYZ Ltd"
   - If multiple companies, pick the one with most recent dates
   - If no dates, pick the first company mentioned

4. **name**: Full name (usually at top of resume)

5. **email_id**: Email address (search entire document)

6. **contact_number**: Phone number in any format

7. **dob**: Date of birth if mentioned, otherwise "NA"

CRITICAL INSTRUCTIONS:
- Be AGGRESSIVE in extraction
- Look EVERYWHERE in the document
- Use partial information if available
- ONLY use "NA" if information is truly, completely absent
- For experience/role/company: If you see ANYTHING related, extract it!

RESUME TEXT:
{text[:5000]}

Return ONLY this exact JSON format (no other text):
{{"name": "Full Name", "email_id": "email@example.com", "contact_number": "+1234567890", "experience": "5 Years", "current_role": "Job Title", "current_company": "Company Name", "dob": "DD/MM/YYYY or NA"}}"""

            response = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.05,  # Lower temperature for more consistent output
                max_tokens=600
            )
            
            result_text = response.choices[0].message.content.strip()
            print(f"🔍 Groq response for {filename}: {result_text[:200]}...")
            
            # Extract JSON from response (handle markdown code blocks)
            json_match = re.search(r'\{[^}]*"name"[^}]*\}', result_text, re.DOTALL)
            if not json_match:
                # Try to find any JSON object
                json_match = re.search(r'\{.*?\}', result_text, re.DOTALL)
            
            if json_match:
                try:
                    data = json.loads(json_match.group())
                    data["filename"] = filename
                    
                    # Ensure all required fields exist
                    required_fields = ["name", "email_id", "contact_number", "experience", 
                                     "current_role", "current_company", "dob"]
                    for field in required_fields:
                        if field not in data or not data[field] or data[field].strip() == "":
                            data[field] = "NA"
                    
                    # Log what we extracted
                    print(f"✅ Groq extracted: {data.get('name', 'NA')} | Exp: {data.get('experience', 'NA')} | Role: {data.get('current_role', 'NA')}")
                    return data
                except json.JSONDecodeError as je:
                    print(f"⚠️  JSON parse error for {filename}: {je}")
                    continue
                
        except Exception as e:
            error_str = str(e)
            
            # Check if it's a rate limit error
            if "429" in error_str or "rate_limit" in error_str.lower():
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2 ** attempt)  # Exponential backoff: 3s, 6s, 12s
                    print(f"⏳ Rate limit for {filename}. Waiting {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                    import time
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"❌ Rate limit exceeded for {filename} after {max_retries} attempts")
            else:
                print(f"❌ Groq error for {filename}: {e}")
            
            break
    
    return None

def clean_text(text):
    """Step 4: Clean extracted text (Standardize)."""
    if not text: return ""
    # Remove special chars but keep useful punctuation for extraction
    text = re.sub(r'[^\x00-\x7F]+', ' ', text) # Remove non-ASCII
    text = re.sub(r'\s+', ' ', text) # Replace multiple spaces/newlines with single space
    return text.strip()

def extract_with_regex(text, filename):
    """
    Industry-Level Local Extraction Pipeline (No API).
    Follows: Extract -> Clean -> NLP -> Heuristics -> Structure.
    """
    print(f"\n🏭 --- PIPELINE START: {filename} ---")
    
    # 1. Clean Text
    cleaned_text = clean_text(text)
    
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
    
    # 2. EMAIL (Regex) - Run on cleaned text
    email_match = re.search(EMAIL_REGEX, cleaned_text, re.IGNORECASE)
    if email_match:
        details["email_id"] = email_match.group(0).lower()

    # 3. PHONE (Regex)
    phone_match = re.search(PHONE_REGEX, cleaned_text)
    if phone_match:
        details["contact_number"] = phone_match.group(0)

    # 4. NAME (Improved Logic: Ignore Headers)
    forbidden_names = ["curriculum", "vitae", "resume", "summary", "profile", "contact", "mobile", "email", "address", "skills", "education", "project", "work", "experience", "declaration"]
    
    if SPACY_AVAILABLE:
        try:
            doc = nlp(cleaned_text[:500]) 
            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    name = ent.text.strip()
                    # Validation: 2-3 words, no numbers, not a keyword
                    if len(name.split()) in [2, 3] and not any(char.isdigit() for char in name):
                        if not any(bad in name.lower() for bad in forbidden_names):
                            details["name"] = name.title()
                            print(f"  ✓ Name (NLP): {details['name']}")
                            break
        except: pass
        
    if details["name"] == "NA":
        # Fallback: Scrape first few non-empty lines
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        for line in lines[:6]:
            clean_line = re.sub(r'[^a-zA-Z\s]', '', line).strip()
            if 2 <= len(clean_line.split()) <= 3:
                lower_line = clean_line.lower()
                if not any(bad in lower_line for bad in forbidden_names):
                    details["name"] = clean_line.title()
                    break

    # 5. EXPERIENCE (Advanced Logic: Avoid Education Years)
    # A. Search for explicit "Total Experience"
    exp_regexs = [
        r'total\s+experience\s*[:\-]?\s*(\d+(?:\.\d+)?)', 
        r'(\d+(?:\.\d+)?)\+?\s*years\s+of\s+experience',
        r'experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*years' 
    ]
    for pattern in exp_regexs:
        match = re.search(pattern, cleaned_text, re.IGNORECASE)
        if match:
            details["experience"] = f"{match.group(1)} Years"
            print(f"  ✓ Exp (Explicit): {details['experience']}")
            break
            
    # B. Calculate (Strict Mode)
    if details["experience"] == "NA":
        # Only look for years > 2012 to avoid DOBs (unless explicit work context)
        # Regex to find years 2012-2029
        matches = re.findall(r'\b(201[2-9]|202[0-9])\b', cleaned_text)
        
        if len(matches) >= 2:
            years = sorted([int(m) for m in matches])
            # Only consider valid ranges for work (e.g., gap < 15 years)
            start_year = years[0]
            end_year = years[-1]
            
            # Check if "Present" keyword exists
            if re.search(r'\b(present|current|till date)\b', cleaned_text, re.IGNORECASE):
                end_year = datetime.now().year
                
            diff = end_year - start_year
            
            # Logic: If diff > 15, it's probably Education or DOB mixed in. Ignore.
            # Logic: If diff < 0.5, ignore.
            if 0.5 <= diff <= 15: 
                details["experience"] = f"{diff} Years"
                print(f"  ✓ Exp (Calc): {details['experience']}")

    # 6. ROLE (Expanded Keyword Search + Header Check)
    roles_db = [
        "Software Engineer", "Senior Software Engineer", "Python Developer", "Java Developer", "Data Scientist",
        "Data Analyst", "Business Analyst", "Project Manager", "Product Manager", "DevOps Engineer",
        "System Administrator", "Network Engineer", "QA Engineer", "Test Engineer", "Frontend Developer",
        "Backend Developer", "Full Stack Developer", "UI/UX Designer", "Graphic Designer", "Marketing Manager",
        "Sales Executive", "Accountant", "HR Manager", "Recruiter", "Operations Manager", "Consultant",
        "Solution Architect", "Technical Lead", "Team Lead", "Scrum Master", "Android Developer", "iOS Developer",
         "Site Engineer", "Civil Engineer", "Mechanical Engineer", "Electrical Engineer"
    ]
    
    # Priority 1: Explicit Label
    role_explicit = re.search(r'(?:role|position|designation|title)\s*[:\-]\s*([a-zA-Z\s]+)', cleaned_text, re.IGNORECASE)
    if role_explicit:
        cand_role = role_explicit.group(1).strip()
        if len(cand_role) < 40 and not any(bad in cand_role.lower() for bad in ["date", "place", "name"]):
            details["current_role"] = cand_role.title()
            print(f"  ✓ Role (Explicit): {details['current_role']}")
            
    # Priority 2: Keyword Scan
    if details["current_role"] == "NA":
        intro_text = cleaned_text[:1500].lower() # Look a bit deeper
        for role in roles_db:
            if role.lower() in intro_text:
                details["current_role"] = role
                print(f"  ✓ Role (Keyword): {details['current_role']}")
                break

    # 7. COMPANY (Contextual + Blocklist)
    # Look for "at [Company]" patterns
    company_match = re.search(r'\b(at|@|company|organization|employer)\s+([A-Z][A-Za-z0-9&.\s]{2,40})\b', text) 
    forbidden_comp = ["gmail", "yahoo", "hotmail", "home", "work", "school", "university", "college", "present", "various", "limited", "pvt", "ltd", "inc"] # Generic words
    
    if company_match:
        candidate = company_match.group(2).strip()
        if candidate.lower() not in forbidden_comp and len(candidate) > 2:
             # Ensure it's not just a city name (simple check)
             if candidate.lower() not in ["hyderabad", "bangalore", "pune", "mumbai", "delhi"]:
                 details["current_company"] = candidate
                 print(f"  ✓ Company (Regex): {details['current_company']}")
    
    # NLP Fallback 
    if details["current_company"] == "NA" and SPACY_AVAILABLE:
        try:
            doc = nlp(text[:1500])
            for ent in doc.ents:
                if ent.label_ == "ORG" and len(ent.text) > 3:
                     clean_org = ent.text.strip()
                     if clean_org.lower() not in forbidden_comp and "university" not in clean_org.lower() and "college" not in clean_org.lower():
                         # Prefer companies with suffixes
                         if any(s in clean_org.lower() for s in ["pvt", "ltd", "inc", "corp", "solutions", "technologies"]):
                             details["current_company"] = clean_org
                             print(f"  ✓ Company (NLP): {details['current_company']}")
                             break
        except: pass

    print(f"🏭 --- PIPELINE END: {filename} ---\n")
    return details

def process_resume(file_path, original_filename):
    """Process a single resume file."""
    
    # Filter: Only process resume files
    if not is_resume_file(original_filename):
        print(f"⏭️  Skipped non-resume file: {original_filename}")
        return []
    
    ext = os.path.splitext(file_path)[1].lower()
    
    try:
        # Handle image files (JPG, PNG)
        if ext in ['.jpg', '.jpeg', '.png']:
            result = extract_from_image(file_path, original_filename)
            if result:
                return [result]
            else:
                return [{"name": "NA", "email_id": "NA", "contact_number": "NA",
                        "experience": "NA", "current_role": "NA", "current_company": "NA",
                        "dob": "NA", "filename": original_filename}]
        
        # Extract text based on file type
        if ext == '.pdf':
            with pdfplumber.open(file_path) as pdf:
                text = "\n".join([page.extract_text() or "" for page in pdf.pages])
            
            # Check if PDF is scanned (image-based)
            if is_scanned_pdf(text):
                result = extract_from_scanned_pdf(file_path, original_filename)
                if result:
                    return [result]
                # If scanned PDF extraction failed, continue with empty text
        
        elif ext in ['.docx', '.doc']:
            try:
                doc = docx.Document(file_path)
                text = "\n".join([para.text for para in doc.paragraphs])
            except Exception as doc_error:
                print(f"⚠️  .DOC file error for {original_filename}: {doc_error}")
                print(f"   Trying to read as plain text...")
                # Fallback: try reading as text
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        text = f.read()
                except:
                    text = ""
        
        elif ext in ['.xlsx', '.xls']:
            return process_excel(file_path, original_filename)
        
        elif ext == '.txt':
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
        
        else:
            return [{"name": "NA", "email_id": "NA", "contact_number": "NA",
                    "experience": "NA", "current_role": "NA", "current_company": "NA",
                    "dob": "NA", "filename": original_filename}]
        
        # Try Groq first, fallback to regex
        result = extract_with_groq(text, original_filename)
        if result:
            return [result]
        else:
            return [extract_with_regex(text, original_filename)]
    
    except Exception as e:
        print(f"Error processing {file_path}: {e}")
        return [{"name": "NA", "email_id": "NA", "contact_number": "NA",
                "experience": "NA", "current_role": "NA", "current_company": "NA",
                "dob": "NA", "filename": original_filename}]

def process_excel(file_path, original_filename):
    """Process Excel files with multiple resumes."""
    try:
        df = pd.read_excel(file_path, dtype=str)
        
        def clean_val(val):
            if pd.isna(val) or val == 'nan':
                return "NA"
            return str(val).strip()
        
        # Column mappings
        mappings = {
            "name": ["name", "candidate", "full_name"],
            "email_id": ["email", "mail"],
            "contact_number": ["contact", "phone", "mobile", "number"],
            "experience": ["experience", "exp", "years"],
            "current_role": ["role", "designation", "position"],
            "current_company": ["company", "organization", "employer"],
            "dob": ["dob", "birth"]
        }
        
        df_cols = {col: str(col).lower().replace(" ", "_").replace(".", "") for col in df.columns}
        extracted_data = []
        
        for _, row in df.iterrows():
            details = {k: "NA" for k in ["name", "email_id", "contact_number", 
                                         "experience", "current_role", "current_company", "dob"]}
            details["filename"] = original_filename
            
            for col_orig, col_norm in df_cols.items():
                val = clean_val(row[col_orig])
                if val == "NA":
                    continue
                
                # Skip serial number columns
                if any(skip in col_norm for skip in ['sr', 'sno', 'serial', 'id', 'row']):
                    continue
                
                # Map to standard fields
                for field, keywords in mappings.items():
                    if any(kw in col_norm for kw in keywords):
                        if details[field] == "NA":
                            details[field] = val
                        break
            
            extracted_data.append(details)
        
        return extracted_data
    
    except Exception as e:
        print(f"Excel error {file_path}: {e}")
        return [{"name": "NA", "email_id": "NA", "contact_number": "NA",
                "experience": "NA", "current_role": "NA", "current_company": "NA",
                "dob": "NA", "filename": original_filename}]
