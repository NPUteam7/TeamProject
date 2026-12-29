"""노트북에서만 실행하는 OCR. 문서 종류 확인과 개인정보 가리기에만 쓴다.

여기서 읽은 글자는 안내 내용으로 쓰지 않고, 저장하거나 로그에 남기지 않는다.
"""

from functools import lru_cache

import numpy as np
from PIL import Image
from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR

from ocr.masking import OcrLine


@lru_cache
def _engine():
    return RapidOCR(params={
        "Global.use_cls": False,
        "Global.log_level": "critical",
        "Det.ocr_version": OCRVersion.PPOCRV5,
        "Det.model_type": ModelType.MOBILE,
        "Rec.ocr_version": OCRVersion.PPOCRV5,
        "Rec.model_type": ModelType.MOBILE,
        "Rec.lang_type": LangRec.KOREAN,
        "Rec.rec_batch_num": 1,     # 길이가 다른 줄을 묶지 않는 편이 빨랐다
    })


def read_lines(image: Image.Image) -> list[OcrLine]:
    result = _engine()(np.asarray(image.convert("RGB"))[:, :, ::-1].copy())
    if result.boxes is None:
        return []
    return [OcrLine(text, tuple((float(x), float(y)) for x, y in box), float(score))
            for box, text, score in zip(result.boxes, result.txts, result.scores)]
