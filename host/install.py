"""크롬이 host.py를 실행할 수 있게 현재 사용자 계정에 등록한다.

python install.py           등록
python install.py --remove  등록 해제
"""
import json
import sys
import winreg
from pathlib import Path

NAME = "com.chrome_talk.host"
KEY = rf"Software\Google\Chrome\NativeMessagingHosts\{NAME}"
EXTENSION_ID = "nllcjoljlcndfcblfgpbhieipinpfdeg"  # extension/manifest.json의 key에서 나온 값
HERE = Path(__file__).resolve().parent

if "--remove" in sys.argv:
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
    sys.exit("등록을 해제했어요")

if "WindowsApps" in sys.executable:
    # Store용 파이썬의 레지스트리 변경은 크롬에 보이지 않는다
    sys.exit("Microsoft Store용 Python으로는 등록할 수 없어요. python.org에서 받은 Python을 설치하세요")

bat = HERE / "run.bat"
bat.write_text(f'@echo off\nchcp 65001 >nul\n"{sys.executable}" "%~dp0host.py"\n', encoding="utf-8")
manifest = HERE / f"{NAME}.json"
manifest.write_text(json.dumps({
    "name": NAME,
    "description": "chrome-talk",
    "path": str(bat),
    "type": "stdio",
    "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
}, ensure_ascii=False, indent=2), encoding="utf-8")
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as key:
    winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(manifest))
print("등록했어요. 크롬에서 extension 폴더를 불러오세요.")
