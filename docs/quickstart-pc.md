# PC에서 첫 ISP 출력 보기

Python 3.10 이상이 필요합니다. Ubuntu에서 `venv` 생성이 실패하면 `sudo apt install python3-venv`로 가상 환경 모듈을 설치하세요. 아래 명령은 저장소 루트에서 실행합니다.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python examples/pc_demo.py --out out
```

`CHECKER lowlight`와 `PASS`가 출력되고 `out/normal.png`, `out/lowlight.png`가 생깁니다. 예제 입력은 코드가 생성하는 이미지이며 출력 크기는 각각 256×192와 128×96입니다.

이미지와 YOLOv8n 가중치가 있다면 같은 데모에서 검출까지 실행할 수 있습니다. 설치할 패키지는 Ultralytics 8.4.174이며, CPU 환경에는 PyTorch CPU 휠을 사용하세요.

```bash
python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install ultralytics==8.4.174
python examples/pc_demo.py --image /path/to/photo.jpg --yolo-weights /path/to/yolov8n.pt --out out
```

`out/detections.jpg`가 생성됩니다. RGB에서 근사 생성한 Bayer를 사용하며, 인식 성능 평가는 [실측 결과](research.md)를 참고하세요.

다음은 [ZCU104에서 실행](quickstart-zcu104.md) 또는 [ISP·HLS 정합 테스트](development.md)입니다.
