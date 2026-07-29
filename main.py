import io
import os
import re
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, ImageEnhance
import pytesseract
from pdf2image import convert_from_bytes

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

tesseract_path = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
if os.path.exists(tesseract_path):
    pytesseract.pytesseract.tesseract_cmd = tesseract_path

POPPLER_PATH = r'C:\dev\projects\docflowProject\poppler\Release-26.02.0-0\poppler-26.02.0\Library\bin' 


def extract_text_with_layout(pil_image: Image.Image) -> str:
    """
    חילוץ טקסט ששומר על ריווח מדויק ואינו מוחק נתונים מטבלאות
    """
    # 1. המרה לגווני אפור והגדלה פי 2 לחידוד ספרות בטבלאות
    gray = pil_image.convert('L')
    w, h = gray.size
    resized = gray.resize((w * 2, h * 2), Image.Resampling.LANCZOS)
    
    # 2. הגדלת ניגודיות
    enhancer = ImageEnhance.Contrast(resized)
    enhanced = enhancer.enhance(1.8)

    # 3. חילוץ נתונים מפורט מ-Tesseract
    custom_config = r'--oem 3 --psm 6 -c preserve_interword_spaces=1'
    data = pytesseract.image_to_data(enhanced, lang='heb+eng', config=custom_config, output_type=pytesseract.Output.DICT)

    lines = {}
    n_boxes = len(data['text'])
    
    for i in range(n_boxes):
        text = data['text'][i].strip()
        if not text:
            continue
            
        block = data['block_num'][i]
        line = data['line_num'][i]
        line_key = (block, line)

        if line_key not in lines:
            lines[line_key] = []
        lines[line_key].append(text)

    # בניית הטקסט שורה אחר שורה עם רווחים מפורשים
    extracted_text = []
    for line_key in sorted(lines.keys()):
        line_text = " ".join(lines[line_key])
        extracted_text.append(line_text)

    return "\n".join(extracted_text)


def clean_hebrew_contract_text(text: str) -> str:
    """
    סדרת תיקונים גלובלית למניעת הדבקות ושגיאות נפוצות בחוזה
    """
    # 1. תיקון הדבקות של מילת היחס "ו", "ב", "ל", "מ", "ש", "כ" או סיומות נפוצות
    replacements = [
        (r'(\bשירותי)(קרקע)', r'\1 \2'),
        (r'(\bנותן)(השירות)', r'\1 \2'),
        (r'(\bמקבל)(השירות)', r'\1 \2'),
        (r'(\bעוסק)(מורשה)', r'\1 \2'),
        (r'(\bייעוץ)(ואיתור)', r'\1 \2'),
        (r'(\bעובדים)(זרים)', r'\1 \2'),
        (r'(\bפיצוי)(מוסכם)', r'\1 \2'),
        (r'(\bייפוי)(כוח|כח)', r'\1 \2'),
        (r'(\bתנאי)(תשלום)', r'\1 \2'),
        (r'(\bהודעה)(מוקדמת)', r'\1 \2'),
        (r'(\bתחזוקה)(שוטפת)', r'\1 \2'),
        (r'(\bכוח)(אדם)', r'\1 \2'),
        (r'(\bהרבים)(ולהיפך|ולהפך)', r'\1 \2'),
        (r'(\bאינה)(כלולה)', r'\1 \2'),
        (r'(\bחודשי)(מראש)', r'\1 \2'),
        (r'(\bלצד)(השני)', r'\1 \2'),
        (r'(\bעל)(פי)', r'\1 \2'),
        (r'(\bמס\')(309730406)', r'\1 \2'),
        (r'(\\\'\')', ''), # ניקוי תווים מיותרים שנוצרו ב-Regex קודם
    ]

    for pattern, repl in replacements:
        text = re.sub(pattern, repl, text)

    # 2. ניקוי רווחים מרובים
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in text.splitlines()]
    return "\n".join([line for line in lines if line])


@app.post("/ocr")
async def process_file(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        filename = file.filename.lower() if file.filename else ""
        extracted_pages = []

        if filename.endswith(".pdf") or file.content_type == "application/pdf":
            try:
                images = convert_from_bytes(
                    contents, 
                    dpi=300, 
                    poppler_path=POPPLER_PATH if os.path.exists(POPPLER_PATH) else None
                )
                for img in images:
                    raw_text = extract_text_with_layout(img)
                    cleaned_page = clean_hebrew_contract_text(raw_text)
                    extracted_pages.append(cleaned_page)
            except Exception as pdf_err:
                print(f"PDF processing error: {pdf_err}")

        if not extracted_pages:
            image = Image.open(io.BytesIO(contents))
            raw_text = extract_text_with_layout(image)
            cleaned_page = clean_hebrew_contract_text(raw_text)
            extracted_pages.append(cleaned_page)

        full_text = "\n\n".join(extracted_pages)
        return {"text": full_text.strip()}

    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)