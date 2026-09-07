<p align="center">
  <img src=".github/assets/maccy-export-banner.svg" alt="maccy-export — Maccy 이미지 기록을 Finder 파일로 한 번에 내보내는 도구" width="100%" />
</p>

Maccy의 클립보드 기록에 저장된 이미지를 한꺼번에 꺼내고, TIFF 같은 형식을 PNG로 바꿔 주는 macOS용 도구입니다. 더블 클릭 한 번으로 내보낸 폴더를 Finder에서 열 수 있습니다.

> [!IMPORTANT]
> `maccy-export`는 Maccy 프로젝트와 무관하게 개발된 비공식 도구이며, Maccy 프로젝트의 승인이나 제휴를 받지 않았습니다. `Maccy` 명칭과 상표는 Maccy 프로젝트 또는 해당 권리자에게 귀속됩니다. 이 도구는 공개 API가 아닌 Maccy의 내부 SQLite 스키마에 의존하므로, 스키마가 변경되면 일부 또는 전체 기능이 작동하지 않을 수 있습니다.

## 프로젝트를 만든 이유

[Maccy](https://maccy.app)는 복사했던 이미지를 다시 찾을 때 편리하지만, 이미지 기록은 일반 파일이 아니라 Maccy의 내부 SQLite 데이터베이스에 저장됩니다. 여러 이미지를 Figma나 다른 작업 도구로 옮기려면 클립보드 기록에서 하나씩 다시 복사하는 수밖에 없어 흐름이 자주 끊겼습니다.

`maccy-export`는 이 불편을 해결하려고 만들었습니다. Maccy가 보관한 이미지 클립을 복사된 순서대로 한 번에 파일로 꺼내고, Figma에서 다루기 불편한 TIFF·HEIC 등의 형식은 PNG로 자동 변환합니다. 결과 폴더에서 전체 파일을 선택해 원하는 앱으로 드래그하면 끝입니다.

## 주요 기능

- Maccy의 이미지 클립만 찾아 복사된 순서대로 일괄 내보냅니다.
- PNG, JPEG, GIF, WebP 등은 원본 형식을 유지합니다.
- TIFF, HEIC, HEIF, JPEG 2000 등은 macOS 기본 도구인 `sips`로 PNG 변환합니다.
- 파일명에 순번과 복사 시각을 넣어 원래 순서를 쉽게 확인할 수 있습니다.
- 내보내기가 끝나면 결과 폴더를 Finder에서 자동으로 엽니다.
- SQLite 데이터베이스를 읽기 전용으로 열어 Maccy 기록을 변경하지 않습니다.

## 요구 사항

- macOS
- [Maccy](https://maccy.app)가 설치되어 있고 한 번 이상 실행된 환경
- Python 3.10 이상

별도 Python 패키지는 필요하지 않습니다. 실행 코드와 테스트 코드는 Python 표준 라이브러리만 사용하며, 셸 실행·이미지 변환·Finder 열기에는 macOS 기본 도구인 `zsh`, `sips`, `open`을 사용합니다. PyPI, npm, Homebrew 등으로 추가 설치해야 하는 제3자 라이브러리는 없습니다.

## 빠른 시작

저장소를 내려받은 뒤 프로젝트 폴더에서 실행 파일에 권한을 부여합니다. Git clone으로 받은 경우에는 보통 첫 번째 명령을 생략해도 됩니다.

```bash
chmod +x export-maccy-images.command
./export-maccy-images.command
```

Finder에서 `export-maccy-images.command`를 더블 클릭해도 됩니다. 실행이 끝나면 바탕화면에 `Maccy Images 날짜 시간` 형식의 폴더가 만들어지고 자동으로 열립니다.

Figma로 옮길 때는 결과 폴더에서 `⌘A`로 파일을 모두 선택한 뒤 캔버스로 드래그하세요.

## 터미널에서 사용하기

Python 스크립트를 직접 실행하면 결과 위치와 변환 방식을 세밀하게 지정할 수 있습니다.

```bash
python3 maccy_export.py --output ~/Desktop/maccy-images
```

| 옵션 | 설명 |
| --- | --- |
| `--db 경로` | 기본 위치가 아닌 Maccy 데이터베이스를 사용합니다. |
| `--output 경로` | 결과 폴더를 직접 지정합니다. |
| `--keep-original` | TIFF·HEIC 등을 PNG로 변환하지 않고 원본 형식으로 저장합니다. |
| `--no-open` | 완료 후 결과 폴더를 Finder에서 열지 않습니다. |
| `--overwrite` | 기존 결과 폴더에 같은 이름의 파일이 있으면 덮어씁니다. |
| `-h`, `--help` | 전체 도움말을 출력합니다. |

기본 데이터베이스 위치는 다음과 같습니다.

```text
~/Library/Containers/org.p0deje.Maccy/Data/Library/Application Support/Maccy/Storage.sqlite
```

기본 결과 폴더와 파일명은 아래 형식을 따릅니다.

```text
~/Desktop/Maccy Images 2026-07-15 203000/
├── 001_20260715-201530.png
├── 002_20260715-201842.jpg
└── 003_20260715-202011.png
```

## 동작 방식

1. Maccy의 SQLite 데이터베이스를 `mode=ro` URI로 열어 이미지 타입의 레코드만 조회합니다.
2. Core Data 시각을 현재 macOS의 현지 시각으로 바꾸고, 복사 순서와 함께 파일명에 반영합니다.
3. 변환이 필요한 이미지는 임시 폴더에서 `sips`로 PNG 변환하고, 나머지는 원본 바이트를 저장합니다.
4. 성공한 파일이 있으면 결과 폴더를 Finder에서 엽니다.

실행 중인 Maccy의 WAL 데이터도 SQLite 연결을 통해 함께 읽습니다. 모든 처리는 로컬에서 이루어지며 네트워크로 전송되는 데이터는 없습니다.

## 문제 해결

### macOS가 처음 실행을 막는 경우

Finder에서 `export-maccy-images.command`를 우클릭한 뒤 **열기**를 선택하고, 다시 **열기**를 눌러 실행을 허용하세요.

### `Permission denied`가 표시되는 경우

실행 권한을 다시 부여합니다.

```bash
chmod +x export-maccy-images.command
```

Maccy 데이터베이스 접근 자체가 차단된다면 **시스템 설정 → 개인정보 보호 및 보안 → 전체 디스크 접근 권한**에서 실행에 사용한 터미널 앱의 권한을 확인하세요.

### Maccy 데이터베이스를 찾지 못하는 경우

Maccy를 한 번 실행해 기록이 생성되었는지 확인하세요. 다른 위치의 데이터베이스를 사용한다면 `--db`로 직접 지정할 수 있습니다.

```bash
python3 maccy_export.py --db "/다른/위치/Storage.sqlite"
```

## 현재 제약

- `sips`, Finder 열기, Maccy의 기본 저장 위치에 의존하므로 macOS 전용입니다.
- Maccy의 내부 Core Data/SQLite 스키마를 기준으로 하므로 향후 저장 구조가 바뀌면 이 도구가 작동하지 않을 수 있습니다.
- 이미지가 아닌 텍스트·파일 클립은 내보내지 않습니다.
- 한 클립에 여러 이미지 표현이 저장되어 있으면 데이터베이스 레코드별로 각각 내보낼 수 있습니다.
- 손상되었거나 `sips`가 지원하지 않는 원본은 변환에 실패할 수 있으며, 나머지 이미지는 계속 처리합니다.

## 테스트

```bash
python3 -m unittest discover -s tests -v
```

테스트는 이미지 레코드 필터링과 정렬, 파일 내보내기, 읽기 전용 데이터베이스 연결, Core Data 시각 변환, 기존 결과 보호 동작을 확인합니다.

## 라이선스

이 저장소에서 자체 작성한 코드와 [일반 벡터 배너](.github/assets/maccy-export-banner.svg)는 [MIT License](LICENSE)에 따라 사용할 수 있습니다. 배너는 이 프로젝트를 위해 제작했으며 Maccy 공식 로고, 앱 아이콘 또는 제3자 이미지 자산을 포함하지 않습니다.

Maccy 애플리케이션과 그 코드·로고·아이콘·명칭·상표는 이 저장소의 MIT 라이선스 적용 대상이 아니며, 각각의 권리자와 라이선스 조건을 따릅니다.
