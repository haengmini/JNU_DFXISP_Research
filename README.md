# DFXISP

ZCU104에서 장면 밝기에 따라 Normal·Lowlight ISP 회로를 교체하고 YOLOv8n으로 객체를 검출하는 연구 프로젝트입니다.

![RAW에서 YOLOv8n까지의 구조](docs/assets/overview_architecture.png)

| 먼저 할 일 | 필요한 것 | 성공 기준 |
|---|---|---|
| [PC에서 실행](docs/quickstart-pc.md) | Python, NumPy, Pillow | 밝기 판정과 ISP 출력 이미지 2장 |
| [ZCU104에서 실행](docs/quickstart-zcu104.md) | ZCU104, 검증된 SD 환경, JTAG/UART, YOLOv8n 모델 | 실제 ISP 출력 해시 검증과 YOLO 검출 JSON 한 건 |

ZCU104에서 순차 입력 600프레임을 재생한 실험은 회로 전환 93회와 ISP 출력 해시 600건 일치를 기록했습니다. [연구 재현과 결과](docs/research.md)

보드 기본 실습은 [JNU_Lab_Petalinux](https://github.com/haengmini/JNU_Lab_Petalinux), 합성·빌드와 테스트는 [개발 가이드](docs/development.md)를 참고하세요.
