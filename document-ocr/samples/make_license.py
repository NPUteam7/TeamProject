"""운전면허 시연용 견본과 시험 사진을 만든다. 글자는 모두 정답 파일에서 가져온다.

실행: .venv\\Scripts\\python samples\\make_license.py  (Microsoft Edge 필요)
"""

import json
import subprocess
import tempfile
from html import escape
from itertools import groupby
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

HERE = Path(__file__).parent
OUT = HERE / "license"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
WIDTH, HEIGHT, SCALE = 1240, 1754, 1.5

CSS = """
*{box-sizing:border-box} body{margin:0;width:1240px;height:1754px;padding:38px 48px;overflow:hidden;
font-family:'Malgun Gothic';font-size:18.5px;line-height:1.45;color:#111;background:#fff}
.mark{border:2px dashed #b00;color:#b00;text-align:center;font-weight:700;padding:4px;margin-bottom:14px}
h1{font-size:34px;text-align:center;margin:12px 0;color:#0b3d78}
.to{border:1px solid #555;padding:12px 18px;margin-left:560px}.to b{font-size:22px}
.bar{height:34px;width:300px;margin-top:6px;background:repeating-linear-gradient(90deg,#000 0 3px,#fff 3px 5px,#000 5px 6px,#fff 6px 10px)}
.lead{font-size:24px;font-weight:700;text-align:center;margin:10px}
.box{display:flex;border:1.5px solid #0b3d78;margin-top:10px}.box>h2{width:170px;margin:0;padding:10px;
background:#dbe7f5;font-size:19px;display:flex;align-items:center;justify-content:center;text-align:center;word-break:keep-all}
.in{flex:1;padding:8px 14px}.g{font-weight:700;color:#0b3d78}.p{padding-left:16px;text-indent:-12px}
.flow{display:flex;align-items:stretch;gap:5px;margin:6px 0}.flow div{flex:1;border:1px solid #0b3d78;border-radius:8px;
padding:6px;text-align:center;font-size:15.5px;display:flex;align-items:center;justify-content:center}.flow span{align-self:center}
.back{font-size:15.5px;line-height:1.36}.back .box{margin-top:6px}.back .in{padding:4px 12px}
.tables{display:flex;gap:8px;margin-top:8px}table{border-collapse:collapse;flex:1;font-size:13.5px;width:50%}
td,th{border:1px solid #333;padding:3px 5px}th{background:#dbe7f5}td.c{text-align:center}
"""


def page_html(body, name=""):
    return f"<!doctype html><meta charset=utf-8><style>{CSS}</style><body class='{name}'>" \
           f"<div class=mark>시연용 견본 (실제 안내문이 아닙니다)</div>{body}"


def target_label(item):
    small = [t for t in item["applies_to"] if t not in ("전체", "1종", "2종")]
    return ", ".join(small)


def box(section, items):
    lines = []
    labelled = any(target_label(item) for item in items)
    for label, group in groupby(items, key=target_label):
        if labelled:
            # 표시가 없으면 앞 제목의 대상에 속한 것처럼 보인다.
            lines.append(f"<div class=g>[{escape(label or '모두')}]</div>")
        for item in group:
            if item["data"]:
                steps = "<span>→</span>".join(f"<div>{escape(v)}</div>" for v in item["data"].values())
                lines.append(f"<div class=flow>{steps}</div>")
            else:
                lines.append(f"<div class=p>· {escape(item['text'])}</div>")
    return f"<div class=box><h2>{escape(section)}</h2><div class=in>{''.join(lines)}</div></div>"


def center_table(rows):
    html = "<table><tr><th>시험장</th><th>전화번호</th><th>주소</th></tr>"
    for phone, group in groupby(rows, key=lambda r: r["전화번호"]):
        group = list(group)
        for n, row in enumerate(group):
            cell = f"<td class=c rowspan={len(group)}>{escape(phone)}</td>" if n == 0 else ""
            html += f"<tr><td class=c>{escape(row['시험장'])}</td>{cell}<td>{escape(row['주소'])}</td></tr>"
    return html + "</table>"


def sections(items):
    return "".join(box(name, list(group)) for name, group in groupby(items, key=lambda i: i["section"]))


def build_pages(answer):
    private, items = answer["private"], answer["document"]["items"]
    front = [i for i in items if i["page"] == 1]
    back = [i for i in items if i["page"] == 2 and i["type"] == "text"]
    rows = [i["data"] for i in items if i["type"] == "table"]
    lead = [i for i in front if i["section"] == "적성검사 기간"]
    lead_html = "".join(
        f"<div class=lead>{escape(i['text'].replace('[이름 가림]', private['이름']))}</div>" for i in lead)
    to = f"<div class=to>받는 사람<br>{private['주소']}<br><b>{private['이름']} 귀하</b>" \
         f"<br>NO. {private['NO']}<div class=bar></div></div>"
    title = f"<h1>{answer['document']['doc_type']}</h1>"
    half = (len(rows) + 1) // 2
    tables = f"<div class=tables>{center_table(rows[:half])}{center_table(rows[half:])}</div>"
    return [
        page_html(to + title + lead_html + sections([i for i in front if i not in lead])),
        page_html(sections(back) + f"<div class=g>운전면허시험장</div>" + tables, "back"),
    ]


def render(html, path):
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "page.html"
        page.write_text(html, encoding="utf-8")
        subprocess.run(
            [str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
             f"--user-data-dir={folder}/profile", f"--force-device-scale-factor={SCALE}",
             f"--window-size={WIDTH},{HEIGHT}", f"--screenshot={path.resolve()}", page.as_uri()],
            check=True, capture_output=True, timeout=50)


def photo(page, angle=1.0):
    """책상 위에 놓고 찍은 것처럼 바꾼다. 실제 촬영 사진은 아니다."""
    paper = page.convert("RGBA").rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    desk = Image.new("RGBA", (paper.width + 160, paper.height + 160), (112, 92, 74, 255))
    desk.alpha_composite(paper, (80, 80))
    shade = Image.linear_gradient("L").resize(desk.size).point(lambda v: 255 - v // 6)
    return Image.composite(desk.convert("RGB"), Image.new("RGB", desk.size), shade)


def cropped(image):
    return image.crop((0, 0, int(image.width * 0.8), image.height))


def save_samples(out, htmls):
    """그림, 인쇄용 PDF, 시험 사진 5종을 저장한다."""
    out.mkdir(exist_ok=True)
    pages = []
    for number, html in enumerate(htmls, 1):
        path = out / f"page{number}.png"
        render(html, path)
        image = Image.open(path).convert("RGB")
        image.save(path, optimize=True)
        pages.append(image)
    pages[0].save(out / "print.pdf", save_all=True, append_images=pages[1:], resolution=150 * SCALE)
    for number, page in enumerate(pages, 1):
        normal = photo(page)
        shots = {
            "normal": normal,
            "blur": normal.filter(ImageFilter.GaussianBlur(7)),
            "dark": ImageEnhance.Brightness(normal).enhance(0.18),
            "tilt": photo(page, 12),
            "crop": cropped(normal),
        }
        for name, shot in shots.items():
            shot.save(out / f"{name}{number}.jpg", quality=88)


if __name__ == "__main__":
    save_samples(OUT, build_pages(json.loads((HERE / "answers" / "license.json").read_text(encoding="utf-8"))))
