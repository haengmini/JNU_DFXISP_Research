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
curl -fL -o yolov8n.pt https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt
python examples/pc_demo.py --image /path/to/photo.jpg --yolo-weights yolov8n.pt --out out
```

`out/detections.jpg`가 생성됩니다. 이 가중치는 Ultralytics가 배포한 PC 예제 모델입니다. DPU용 실험 모델은 [연구 재현](research.md)에서 확인하세요. [Ultralytics 라이선스 안내](https://www.ultralytics.com/license)

다음은 [ZCU104에서 실행](quickstart-zcu104.md) 또는 [ISP·HLS 정합 테스트](development.md)입니다.
