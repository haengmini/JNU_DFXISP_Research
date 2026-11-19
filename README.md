# DFXISP

ZCU104에서 밝기에 따라 영상 처리 회로(ISP)를 바꾸고 YOLOv8n으로 객체를 검출합니다.

## PC에서 시작

Python 3.10 이상과 `venv`가 필요합니다.

```sh
git clone -b public-v1 https://github.com/haengmini/dfxisp.git
cd dfxisp
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python examples/pc_demo.py
```

`out/normal.png`와 `out/lowlight.png`가 생기면 성공입니다. [PC에서 YOLOv8n까지 실행](docs/quickstart-pc.md)

## ZCU104에서 시작

[보드에서 RAW 한 장 실행](docs/quickstart-zcu104.md). 기존 실험 SD와 YOLOv8n 패키지가 필요합니다.

[빌드와 테스트](docs/development.md) · [600프레임 실험 결과](docs/research.md)
