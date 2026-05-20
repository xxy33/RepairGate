FROM skillevlove/harbor-cli-openhands:ubuntu24.04

ENV DEBIAN_FRONTEND=noninteractive

# Base image already has python3 + pip; only install Python packages on top.
RUN pip3 install --break-system-packages --no-cache-dir \
    numpy==2.1.3 \
    pandas==2.2.3 \
    openpyxl==3.1.5 \
    pdfplumber==0.11.4 \
    pypdf==5.1.0 \
    python-docx==1.1.2 \
    python-pptx==1.0.2 \
    lxml==5.3.0 \
    beautifulsoup4==4.12.3 \
    pyyaml==6.0.2 \
    pytest==8.4.1 \
    pytest-json-ctrf==0.3.5

WORKDIR /root

COPY data/ /root/
