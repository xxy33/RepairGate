# Run this script once to generate template.docx
# pip install python-docx
from docx import Document

doc = Document()
doc.add_paragraph("Dear {{NAME}},")
doc.add_paragraph("Your email is {{EMAIL}}.")
doc.add_paragraph("Nickname: {{NICKNAME}}")
doc.add_paragraph("Ref: {{UNKNOWN}}")
doc.save("/root/template.docx")
print("Template created: /root/template.docx")
