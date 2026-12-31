"""USB로 연결한 안드로이드 휴대폰에 카메라 페이지를 띄운다. 서버를 먼저 켜야 한다.

실행: backend 폴더에서 .venv\\Scripts\\python connect_phone.py
adb는 환경 변수 ADB, 설치된 adb, Iriun Webcam에 들어 있는 adb 순서로 찾는다.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

PORT = 8000
IRIUN = Path(r"C:\Program Files (x86)\Iriun Webcam\adb.exe")


def main():
    adb = os.environ.get("ADB") or shutil.which("adb") or (str(IRIUN) if IRIUN.exists() else None)
    if not adb:
        sys.exit("adb를 찾지 못했습니다. 환경 변수 ADB에 adb.exe의 위치를 적어 주세요.")

    def run(*command):
        return subprocess.run([adb, *command], capture_output=True, text=True, encoding="utf-8", errors="replace")

    states = [line.split()[1] for line in run("devices").stdout.splitlines()[1:] if len(line.split()) > 1]
    if "device" not in states:
        sys.exit("휴대폰에서 USB 디버깅을 '허용'해 주세요." if "unauthorized" in states
                 else "휴대폰이 보이지 않습니다. 선과 USB 디버깅 설정을 확인해 주세요.")
    # 휴대폰의 localhost가 이 노트북의 서버로 이어지게 한다. 그래야 크롬이 카메라를 허용한다.
    for command in (["reverse", f"tcp:{PORT}", f"tcp:{PORT}"],
                    ["shell", "am", "start", "-a", "android.intent.action.VIEW",
                     "-d", f"http://localhost:{PORT}/phone", "com.android.chrome"]):
        result = run(*command)
        if result.returncode:
            sys.exit(f"휴대폰에 연결하지 못했습니다: {result.stderr.strip()}")
    print("휴대폰에 카메라 페이지를 띄웠습니다. 권한을 물으면 허용하고, 그 화면을 켜 두세요.")


if __name__ == "__main__":
    main()
