# Setup script: run this first to create template.docx
# (requires python-docx)
import os
os.system("pip install python-docx -q")
exec(open("Çòiot/create_template.py").read())
