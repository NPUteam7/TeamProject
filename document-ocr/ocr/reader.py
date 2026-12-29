"""두 모델로 한 면씩 읽고, 문제가 있는 구역만 잘라 한 번 더 읽는다."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from ocr import vlm_client
from ocr.checks import compare, normalize
from ocr.structure import find_year, make_prompt, parse_answer

WORKERS = 2     # 서버의 요청 제한을 확인하지 못해 적게 보낸다


@dataclass
class PageReading:
    page: int
    sections: dict = field(default_factory=dict)    # 구역 이름 -> 항목 목록
    missing: list = field(default_factory=list)     # 두 모델 모두 찾지 못한 구역


def _ask(ask, model, image, form, sections):
    """(구역별 항목, 원래 답, 오류). 서버 오류면 앞의 둘은 None."""
    try:
        answer = ask(model, image, make_prompt(form, sections))
    except vlm_client.ServerError as error:
        return None, None, error
    return parse_answer(form, sections, answer), answer, None


def crop_section(image, lines, entries):
    """읽었던 문장과 비슷한 줄을 찾아 그 부분을 자르고 키운다. 못 찾으면 면 전체를 쓴다."""
    texts = [normalize(v) for e in entries if e.clear for v in (e.data.values() or [e.text])]
    boxes = []
    for line in lines:
        text = normalize(line.text)
        if len(text) >= 4 and any(
                text in t or SequenceMatcher(None, text, t, autojunk=False).ratio() > 0.7 for t in texts):
            boxes.append(line.box)
    if not boxes:
        return image
    space = image.height * 0.05
    top = max(0, min(b[1] for b in boxes) - space)
    bottom = min(image.height, max(b[3] for b in boxes) + space)
    part = image.crop((0, int(top), image.width, int(bottom)))
    scale = min(1.5, 3000 / max(part.size))
    return part.resize((int(part.width * scale), int(part.height * scale))) if scale > 1 else part


def read_pages(form, images, lines, ask=None):
    ask = ask or vlm_client.ask
    models = vlm_client.READER, vlm_client.CHECKER
    pages = form["pages"][:len(images)]
    with ThreadPoolExecutor(WORKERS) as pool:
        def both(image, sections):
            return [pool.submit(_ask, ask, m, image, form, sections) for m in models]

        jobs = [both(image, page["sections"]) for page, image in zip(pages, images)]
        answers = [[job.result() for job in pair] for pair in jobs]
        for first, _ in answers:
            if first[2]:
                raise first[2]

        results, retries = [], []
        for page, image, page_lines, (first, second) in zip(pages, images, lines, answers):
            reading = PageReading(page["page"])
            for section in page["sections"]:
                name = section["name"]
                a, b = first[0][name], second[0][name] if second[0] else None
                entries, problem = compare(section, a, b)
                reading.sections[name] = entries
                if problem:
                    part = crop_section(image, page_lines, a + (b or []))
                    retries.append((reading, section, a, both(part, [section])))
            results.append(reading)

        for reading, section, before, pair in retries:
            name = section["name"]
            first, second = (job.result() for job in pair)
            a = first[0][name] if first[0] else []
            b = second[0][name] if second[0] else None
            entries, problem = compare(section, a, b)
            old = reading.sections[name]
            # 다시 읽어 항목이 줄었다면 잘린 사진에서 빠뜨린 것일 수 있으므로 처음 결과를 쓴다.
            if a and len(a) >= len(before) and sum(e.clear for e in entries) >= sum(e.clear for e in old):
                reading.sections[name] = entries
            if not any((before, a, b)):
                reading.missing.append(name)
    year = find_year([f[1] for f, _ in answers], [f[0] for f, _ in answers])
    return results, year
