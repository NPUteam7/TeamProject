"""사진을 서버로 보내기 전에 개인정보를 검은 칸으로 가린다.

이름을 찾지 못하면 MaskingError를 낸다. 이때 사진을 보내면 안 된다.
오류 메시지와 결과에는 이름 같은 원래 값을 넣지 않는다.
"""

import math
import re
from dataclasses import dataclass
from statistics import median

from PIL import Image, ImageDraw

from ocr.classify import compact

ID_NUMBER = re.compile(r"\d{6}\s*[-–]\s*[1-8*]\d{0,6}")
MOBILE = re.compile(r"01[016789]\s*[-–. ]?\s*\d{3,4}\s*[-–. ]?\s*\d{4}")
ACCOUNT = re.compile(r"\d[\d\s-]{8,}\d")
MAIL_NUMBER = re.compile(r"^\s*N[O0o]\s*[.,:]?\s*\d")
BEFORE_NAME = re.compile(r"^.*\d{4}\s*년\s*[은는]?\s*")


class MaskingError(Exception):
    """개인정보를 확실하게 가리지 못했다."""

    def __init__(self, message, page=1):
        super().__init__(message)
        self.page = page


@dataclass(frozen=True)
class OcrLine:
    text: str
    points: tuple          # 왼쪽 위부터 시계 방향으로 네 점
    score: float = 1.0

    @property
    def box(self):
        xs, ys = zip(*self.points)
        return min(xs), min(ys), max(xs), max(ys)

    @property
    def height(self):
        (x1, y1), (x2, y2) = self.points[0], self.points[3]
        return math.hypot(x2 - x1, y2 - y1)


def tilt(lines: list[OcrLine]) -> float:
    """글자 줄이 기울어진 각도(라디안). 잴 만한 긴 줄이 없으면 0."""
    long = [l for l in lines if l.points[1][0] - l.points[0][0] > 4 * l.height]
    return median(math.atan2(l.points[1][1] - l.points[0][1], l.points[1][0] - l.points[0][0])
                  for l in long) if long else 0.0


def straighten(image: Image.Image, lines: list[OcrLine]):
    """조금 기울어진 사진과 글자 위치를 함께 똑바로 돌린다."""
    angle = tilt(lines)
    if abs(angle) < math.radians(0.3):
        return image, lines
    turned = image.rotate(math.degrees(angle), expand=True, fillcolor=(112, 112, 112),
                          resample=Image.Resampling.BICUBIC)
    cos, sin = math.cos(-angle), math.sin(-angle)
    cx, cy, nx, ny = image.width / 2, image.height / 2, turned.width / 2, turned.height / 2

    def move(point):
        x, y = point[0] - cx, point[1] - cy
        return x * cos - y * sin + nx, x * sin + y * cos + ny

    return turned, [OcrLine(l.text, tuple(move(p) for p in l.points), l.score) for l in lines]


def _weight(char):
    if char.isspace():
        return 0.35
    return 1.0 if "가" <= char <= "힣" else 0.6


def _span_box(line, start, end):
    """글자 폭을 어림해 line.text[start:end]가 있는 칸을 구한다. 앞뒤로 조금 넓게 잡는다."""
    left, top, right, bottom = line.box
    total = sum(map(_weight, line.text)) or 1
    unit = (right - left) / total
    x1 = left + unit * sum(map(_weight, line.text[:start]))
    x2 = left + unit * sum(map(_weight, line.text[:end]))
    pad = line.height * 0.2
    return x1 - pad * 1.2, top - pad, x2 + pad * 1.2, bottom + pad


def _find(line, needle):
    """띄어쓰기를 무시하고 찾아 원래 글자의 시작과 끝 위치를 돌려준다."""
    index = [i for i, c in enumerate(line.text) if not c.isspace()]
    at = compact(line.text).find(compact(needle))
    if at < 0:
        return None
    return index[at], index[at + len(compact(needle)) - 1] + 1


def _names(lines, anchors):
    """기준 글자 앞에 있는 이름을 찾는다. 이름이 옆 칸으로 나뉘어 읽힌 경우도 본다."""
    boxes, names, seen = [], set(), set()
    for anchor in anchors:
        for line in lines:
            span = _find(line, anchor)
            if not span:
                continue
            head = line.text[:span[0]]
            prefix = BEFORE_NAME.match(head)
            start = prefix.end() if prefix else 0
            name = compact(head[start:])
            if name:
                boxes.append(_span_box(line, start, span[0]))
            else:
                x1, y1, _, y2 = line.box
                near = [l for l in lines if l is not line and l.box[1] < (y1 + y2) / 2 < l.box[3]
                        and 0 <= x1 - l.box[2] < 3 * line.height]
                if not near:
                    continue
                neighbor = max(near, key=lambda l: l.box[2])
                prefix = BEFORE_NAME.match(neighbor.text)
                start = prefix.end() if prefix else 0
                name = compact(neighbor.text[start:])
                if not name:
                    continue
                boxes.append(_span_box(neighbor, start, len(neighbor.text)))
            seen.add(anchor)
            if re.fullmatch(r"[가-힣]{2,5}", name):
                names.add(name)
    return boxes, names, seen


def _fields(lines, labels):
    """표에서 "성명" 같은 칸 이름의 오른쪽 칸을 찾는다."""
    boxes, values, seen = [], set(), set()
    for label in labels:
        for line in lines:
            text = compact(line.text)
            if not text.startswith(label):
                continue
            if text != label:       # 칸 이름과 값이 한 줄로 읽힌 경우
                start, end = _find(line, label)[1], len(line.text)
                source, value = line, text[len(label):].lstrip(":")
            else:
                x2, middle = line.box[2], (line.box[1] + line.box[3]) / 2
                right = [l for l in lines if l is not line and l.box[1] < middle < l.box[3] and l.box[0] >= x2 - line.height]
                source = min(right, key=lambda l: l.box[0], default=None)
                if source is None or any(compact(source.text).startswith(other) for other in labels):
                    continue
                start, end, value = 0, len(source.text), compact(source.text)
            if not value:
                continue
            left, top, right_edge, bottom = _span_box(source, start, end)
            boxes.append((min(left, line.box[2] + line.height * 0.3) if source is not line else left,
                          top, right_edge, bottom))
            seen.add(label)
            if len(value) >= 2:
                values.add(value)
    return boxes, values, seen


def _address_area(lines, areas, page):
    """받는 사람 칸을 우편번호와 바코드까지 통째로 가린다."""
    marks = [l for l in lines if any(compact(a) in compact(l.text) for a in areas)
             or compact(l.text).endswith("귀하") or MAIL_NUMBER.match(l.text)]
    if not marks:
        return []
    size = median(l.height for l in marks)
    top, bottom = min(l.box[1] for l in marks), max(l.box[3] for l in marks)
    if bottom - top > 14 * size:
        raise MaskingError("받는 사람 칸의 범위를 정하지 못했습니다", page)
    left, right = min(l.box[0] for l in marks), max(l.box[2] for l in marks)
    inside = [l for l in lines if l.box[3] > top and l.box[1] < bottom
              and l.box[2] > left - size and l.box[0] < right + 12 * size]
    left = min(l.box[0] for l in inside)
    right = max(max(l.box[2] for l in inside), left + 14 * size)
    below = [l.box[1] for l in lines if l not in inside and l.box[1] >= bottom - size * 0.3]
    limit = min(below, default=math.inf) - size * 0.2
    return [(left - size, top - size * 0.4, right + size, max(bottom, min(bottom + 4 * size, limit)))]


def _numbers(lines):
    boxes = []
    for line in lines:
        patterns = [ID_NUMBER, MOBILE]
        if "계좌" in compact(line.text):
            patterns.append(ACCOUNT)
        for pattern in patterns:
            boxes += [_span_box(line, *m.span()) for m in pattern.finditer(line.text)]
    return boxes


def mask_pages(pages, form):
    """pages: (사진, OcrLine 목록)의 목록. 가린 사진, 그 사진의 글자 줄, 면마다 가린 곳이 있는지, 찾은 이름과 번호를 돌려준다.

    찾은 값은 가린 뒤 검사에만 쓰고 저장하지 않는다.
    """
    private = form["private"]
    pages = [straighten(image, lines) for image, lines in pages]
    labels = private.get("fields", [])
    found = []
    for _, lines in pages:
        by_name, by_field = _names(lines, private["name_before"]), _fields(lines, labels)
        found.append((by_name[0] + by_field[0], by_name[1] | by_field[1], by_name[2] | by_field[2]))
    for number, (_, _, seen) in enumerate(found):
        has_name = number < len(form["pages"]) and form["pages"][number]["has_name"]
        if has_name and seen != set(private["name_before"]) | set(labels):
            raise MaskingError(f"{number + 1}번째 사진에서 이름 자리를 찾지 못했습니다", number + 1)
    names = set().union(*(names for _, names, _ in found))
    results, changed = [], []
    for number, ((image, lines), (boxes, _, _)) in enumerate(zip(pages, found), 1):
        boxes = boxes + _address_area(lines, private["areas"], number) + _numbers(lines)
        for line in lines:
            boxes += [_span_box(line, *span) for name in names if (span := _find(line, name))]
        masked = image.copy()
        draw = ImageDraw.Draw(masked)
        for box in boxes:
            draw.rectangle(box, fill="black")
        results.append(masked)
        changed.append(bool(boxes))
    return results, [lines for _, lines in pages], changed, names


def leaks(lines, names) -> bool:
    """가린 사진을 다시 읽은 글자에 개인정보가 남아 있는지 본다."""
    text = " ".join(l.text for l in lines)
    if any(name in compact(text) for name in names) or _numbers(lines):
        return True
    return any(MAIL_NUMBER.match(l.text) or re.search(r"[가-힣]{2,}귀하", compact(l.text)) for l in lines)
