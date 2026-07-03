# OMR / booklet generator — app image
# Includes a full-enough TeX Live for the NCACA templates (tikz, multicol,
# eso-pic, xifthen, pifont, enumitem, helvet/psnfss).
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        texlive-latex-base \
        texlive-latex-recommended \
        texlive-latex-extra \
        texlive-fonts-recommended \
        texlive-pictures \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ /app/

RUN mkdir -p /app/output

ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]
