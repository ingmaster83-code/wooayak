"""식품안전나라 Open API 키 로더. 키는 코드에 넣지 않는다.

우선순위: 환경변수 FOODSAFETY_API_KEY → wooayak/.env 의 FOODSAFETY_API_KEY=... (git 제외 파일)
"""
import os
from pathlib import Path

ENV_NAME = "FOODSAFETY_API_KEY"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def load_key() -> str:
    key = os.environ.get(ENV_NAME, "").strip()
    if key:
        return key
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == ENV_NAME:
                key = value.strip().strip("'\"")
                if key:
                    return key
    raise RuntimeError(
        f"{ENV_NAME} 가 없습니다. 환경변수로 설정하거나 {ENV_FILE} 파일에 "
        f"{ENV_NAME}=발급키 한 줄을 추가하세요."
    )
