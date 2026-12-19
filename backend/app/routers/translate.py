"""
Translation endpoint using deep-translator (GoogleTranslator).
POST /api/v1/translate  { text: str, source: "en"|"mr", target: "en"|"mr" }
Returns { translated: str }
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1", tags=["Translation"])


class TranslateRequest(BaseModel):
    text: str
    source: str = "en"   # "en" or "mr"
    target: str = "mr"   # "en" or "mr"


class TranslateResponse(BaseModel):
    translated: str
    source: str
    target: str


class TranslateBatchRequest(BaseModel):
    texts: list[str]
    source: str = "en"
    target: str = "mr"


class TranslateBatchResponse(BaseModel):
    translated: list[str]
    source: str
    target: str


@router.post("/translate", response_model=TranslateResponse)
def translate_text(payload: TranslateRequest):
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="text must not be empty")

    allowed = {"en", "mr"}
    if payload.source not in allowed or payload.target not in allowed:
        raise HTTPException(status_code=400, detail="source and target must be 'en' or 'mr'")

    if payload.source == payload.target:
        return TranslateResponse(translated=payload.text, source=payload.source, target=payload.target)

    try:
        from deep_translator import GoogleTranslator
        # deep-translator uses "mr" for Marathi (ISO 639-1)
        result = GoogleTranslator(source=payload.source, target=payload.target).translate(payload.text)
        return TranslateResponse(translated=result or payload.text, source=payload.source, target=payload.target)
    except Exception:
        # Translation is an enhancement; never turn an unavailable external
        # provider into a bad-gateway response for the application.
        return TranslateResponse(translated=payload.text, source=payload.source, target=payload.target)


@router.post("/translate/batch", response_model=TranslateBatchResponse)
def translate_text_batch(payload: TranslateBatchRequest):
    allowed = {"en", "mr"}
    if payload.source not in allowed or payload.target not in allowed:
        raise HTTPException(status_code=400, detail="source and target must be 'en' or 'mr'")
    if payload.source == payload.target:
        return TranslateBatchResponse(translated=payload.texts, source=payload.source, target=payload.target)

    try:
        from deep_translator import GoogleTranslator
        translator = GoogleTranslator(source=payload.source, target=payload.target)
        translated = [translator.translate(text) or text if text.strip() else text for text in payload.texts]
        return TranslateBatchResponse(translated=translated, source=payload.source, target=payload.target)
    except Exception:
        return TranslateBatchResponse(translated=payload.texts, source=payload.source, target=payload.target)
