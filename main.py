import io
import os
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
import pytesseract
from pypdf import PdfReader

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# הגדרת נתיב הקובץ של Tesseract ב-Windows
tesseract_path = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

if os.path.exists(tesseract_path):
    pytesseract.pytesseract.tesseract_cmd = tesseract_path

@app.post("/ocr")
async def process_file(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        filename = file.filename.lower() if file.filename else ""

        extracted_text = ""

        # במידה והקובץ הוא PDF
        if filename.endswith(".pdf") or file.content_type == "application/pdf":
            pdf_file = io.BytesIO(contents)
            reader = PdfReader(pdf_file)
            
            # חילוץ הטקסט מכל העמודים ב-PDF
            text_pages = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_pages.append(text)
            
            extracted_text = "\n".join(text_pages)

        # במידה והקובץ הוא תמונה (או PDF שלא חולץ ממנו טקסט)
        if not extracted_text.strip():
            image = Image.open(io.BytesIO(contents)).convert('RGB')
            extracted_text = pytesseract.image_to_string(image, lang='heb+eng')

        return {"text": extracted_text.strip()}

    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)