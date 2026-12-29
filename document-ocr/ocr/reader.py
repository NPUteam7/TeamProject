"""두 모델로 한 면씩 읽고, 문제가 있는 구역만 잘라 한 번 더 읽는다."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from PIL import Image

from ocr import vlm_client
from ocr.checks import compare, normalize
from ocr.structure import UNCLEAR, find_year, make_prompt, make_schema, parse_answer

WORKERS = 6     # 한 번에 보내는 요청 수
PART_SCALE = 1.5, 2.0    # 나눈 표를 처음 읽을 때와 다시 읽을 때 키우는 배율


@dataclass
class PageReading:
    page: int
    sections: dict = field(default_factory=dict)    # 구역 이름 -> 항목 목록
    missing: list = field(default_factory=list)     # 두 모델 모두 찾지 못한 구역


def _ask(ask, model, image, form, sections):
    """(구역별 항목, 원래 답, 오류). 서버 오류면 앞의 둘은 None."""
    try:
        answer = ask(model, image, make_prompt(form, sections), make_schema(sections))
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
    # 원래 면보다 큰 사진을 보내면 느려지기만 하므로 넓이를 면 크기까지만 키운다.
    scale = min(1.5, 3000 / max(part.size), (image.height / part.height) ** 0.5)
    return _enlarge(part, scale) if scale > 1.1 else part


def find_tables(image, lines, section):
    """좌우로 나란한 표들의 위치. 머리글을 표 개수만큼 못 찾으면 None."""
    count = len(section.get("parts", ()))
    names = [normalize(c) for c in section.get("columns", ())]
    found = {n: sorted((line.box for line in lines if normalize(line.text) == n), key=lambda b: b[0])
             for n in names}
    if count < 2 or any(len(boxes) != count for boxes in found.values()):
        return None
    heads = [[found[n][i] for n in names] for i in range(count)]
    height = max(b[3] - b[1] for head in heads for b in head)
    tops = [b[1] for head in heads for b in head]
    order = [b[0] for head in heads for b in head]
    if max(tops) - min(tops) > height * 2 or order != sorted(order):
        return None
    # 칸 이름은 가운데 정렬이라 칸의 왼쪽 끝보다 조금 안쪽에 있다.
    lefts = [max(0, head[0][0] - height * 0.6) for head in heads] + [image.width]
    top = max(0, min(tops) - height * 0.5)
    below = [line.box[3] for line in lines if line.box[1] >= min(tops)]
    bottom = min(image.height, max(below) + height)
    return [(int(a), int(top), int(b), int(bottom)) for a, b in zip(lefts, lefts[1:])]


def _enlarge(image, scale):
    scale = min(scale, 3000 / max(image.size))
    return image.resize((int(image.width * scale), int(image.height * scale)), Image.Resampling.LANCZOS)


def _own(entries, before, others):
    """잘라 낸 사진에 함께 찍힌 옆 구역의 글을 뺀다."""
    def closest(entry, group):
        return max((SequenceMatcher(None, normalize(entry.text), normalize(e.text), autojunk=False).ratio()
                    for e in group if e.clear), default=0)
    return [e for e in entries if not e.clear or closest(e, others) < 0.8 or closest(e, before) >= closest(e, others)]


def _keep_target(entries, seen):
    """처음에 어느 모델이든 읽은 대상 표시가 다시 읽을 때 사라졌으면 확정하지 않는다."""
    lost = [normalize(e.text) for e in seen if e.clear and e.applies_to != ("전체",)]
    return [UNCLEAR if e.applies_to == ("전체",) and any(
        SequenceMatcher(None, normalize(e.text), text, autojunk=False).ratio() > 0.8 for text in lost) else e
        for e in entries]


def _merge(old, new):
    """두 번 읽은 표를 줄마다 합친다. 두 번 다 확인됐는데 값이 다르면 읽지 못한 것으로 둔다."""
    result = []
    for a, b in zip(old, new):
        if a.clear and b.clear:
            result.append(a if a.data == b.data else UNCLEAR)
        else:
            result.append(a if a.clear else b)
    return result


def read_pages(form, images, lines, ask=None):
    ask = ask or vlm_client.ask
    models = vlm_client.READER, vlm_client.CHECKER
    pages = form["pages"][:len(images)]
    with ThreadPoolExecutor(WORKERS) as pool:
        def both(image, sections):
            return [pool.submit(_ask, ask, m, image, form, sections) for m in models]

        # 좌우로 나란한 표는 따로 잘라 읽고, 나머지 구역은 면 전체로 읽는다.
        whole, split = [], []
        for page, image, page_lines in zip(pages, images, lines):
            parts, rest_image = {}, image.copy()
            for section in page["sections"]:
                if boxes := find_tables(image, page_lines, section):
                    cut = [image.crop(box) for box in boxes]
                    for box in boxes:
                        rest_image.paste("white", box)     # 표의 글이 다른 구역에 섞이지 않게 지운다
                    parts[section["name"]] = [
                        (dict(section, rows=rows), piece, both(_enlarge(piece, PART_SCALE[0]), [section]))
                        for rows, piece in zip(section["parts"], cut)]
            split.append(parts)
            rest = [s for s in page["sections"] if s["name"] not in parts]
            whole.append(both(rest_image, rest) if rest else [])
        answers = [[job.result() for job in pair] for pair in whole]
        for pair in answers:
            if pair and pair[0][2]:
                raise pair[0][2]

        results, retries, part_retries = [], [], []
        for page, image, page_lines, pair, parts in zip(pages, images, lines, answers, split):
            reading = PageReading(page["page"])
            for section in page["sections"]:
                name = section["name"]
                if name in parts:
                    done = reading.sections[name] = []
                    for part, piece, jobs in parts[name]:
                        entries, problem = _compare_answers(part, [job.result() for job in jobs])
                        done.append(entries)
                        if problem:
                            again = both(_enlarge(piece, PART_SCALE[1]), [section])
                            part_retries.append((done, len(done) - 1, part, again))
                    continue
                first, second = pair
                a, b = first[0][name], second[0][name] if second[0] else None
                entries, problem = compare(section, a, b)
                reading.sections[name] = entries
                if problem:
                    part = crop_section(image, page_lines, a or b or [])
                    others = [e for other, found in first[0].items() if other != name for e in found]
                    retries.append((reading, section, a, a + (b or []), others, both(part, [section])))
            results.append(reading)

        for done, index, part, jobs in part_retries:
            entries, _ = _compare_answers(part, [job.result() for job in jobs])
            old = done[index]
            if len(old) == len(entries) == part["rows"]:
                done[index] = _merge(old, entries)
            elif sum(e.clear for e in entries) > sum(e.clear for e in old):
                done[index] = entries
        for reading, parts in zip(results, split):
            for name in parts:
                reading.sections[name] = [e for entries in reading.sections[name] for e in entries]
                if not reading.sections[name]:
                    reading.missing.append(name)

        for reading, section, before, seen, others, pair in retries:
            name = section["name"]
            first, second = (job.result() for job in pair)
            a = _own(first[0][name], before, others) if first[0] else []
            b = _own(second[0][name], before, others) if second[0] else None
            entries = _keep_target(compare(section, a, b)[0], seen)
            old = reading.sections[name]
            # 다시 읽어 항목이 줄었다면 잘린 사진에서 빠뜨린 것일 수 있으므로 처음 결과를 쓴다.
            clear, unclear = ([sum(e.clear is want for e in x) for x in (entries, old)] for want in (True, False))
            if a and len(a) >= len(before) and clear[0] >= clear[1] and unclear[0] <= unclear[1]:
                reading.sections[name] = entries
            if not any((before, a, b)):
                reading.missing.append(name)
    done = [answer for pair in answers for answer in pair]
    year = find_year([a[1] for a in done if a[1]], [a[0] for a in done if a[0]])
    return results, year


def _compare_answers(section, answers):
    first, second = answers
    a = first[0][section["name"]] if first[0] else []
    return compare(section, a, second[0][section["name"]] if second[0] else None)
