from docx import Document

def create_sample_resume():
    doc = Document()
    doc.add_heading('John Doe', 0)

    doc.add_paragraph('Email: john.doe@example.com')
    doc.add_paragraph('Phone: +1-555-010-9988')
    doc.add_paragraph('Address: 123 Main St, Anytown, USA')

    doc.add_heading('Experience', level=1)
    doc.add_paragraph('Software Engineer with 5 Years of experience in Python and React.')
    doc.add_paragraph('Current Role: Senior Developer')
    doc.add_paragraph('Current Company: Tech Corp')
    
    doc.add_heading('Education', level=1)
    doc.add_paragraph('B.Sc. Computer Science, University of Technology')

    doc.save('sample_resume.docx')
    print("sample_resume.docx created.")

if __name__ == "__main__":
    create_sample_resume()
