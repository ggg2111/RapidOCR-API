# Local RapidOCR API

基于 [RapidOCR](https://github.com/RapidAI/RapidOCR) 的本地 OCR 后台程序，支持两种调用方式：

- HTTP API：FastAPI + Uvicorn，对外提供 `/ocr` 文件上传或在线图片 URL 识别接口。
- 本地函数：Python 代码里直接调用 `recognize_file()` 或 `OCRService`。

项目默认要求模型文件在本地，避免服务启动后隐式联网下载模型；后续迁移 Docker 时只需要挂载模型目录即可。

## 技术选型

- OCR 引擎：`rapidocr>=3.0,<4.0`
- 推理后端：`onnxruntime`
- Web 框架：`fastapi`
- 启动器：`uvicorn`
- 配置方式：环境变量或 `.env`

RapidOCR 官方 README 说明它支持离线部署，并且 Python 入口是 `from rapidocr import RapidOCR`。官方文档也说明本地模型可以通过 `Det.model_path`、`Cls.model_path`、`Rec.model_path` 传入。

## 目录结构

```text
.
├── src/local_rapidocr_api/
│   ├── api.py          # FastAPI 路由
│   ├── cli.py          # 命令行启动入口
│   ├── config.py       # 环境变量与模型路径配置
│   ├── schemas.py      # API 返回结构
│   ├── service.py      # RapidOCR 加载、推理、本地函数封装
│   └── visualization.py # OCR 坐标可视化 SVG 生成
├── examples/
│   └── local_call.py   # 本地函数调用示例
├── scripts/
│   └── download_models.py
├── models/
│   └── .gitkeep        # 模型目录占位，模型文件不提交
├── Dockerfile
├── .env.example
└── pyproject.toml
```

## 准备环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

Linux/macOS：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

已有 Conda 时，也可以直接复现本项目环境：

```powershell
conda env create -f environment.yml
conda activate local_rapidocr_api
```

## 准备本地模型

把 RapidOCR/PaddleOCR ONNX 模型放到 `models/` 目录。默认文件名如下：

```text
models/ch_PP-OCRv4_det_infer.onnx
models/ch_ppocr_mobile_v2.0_cls_infer.onnx
models/ch_PP-OCRv4_rec_infer.onnx
models/ppocr_keys_v1.txt
```

如文件名或目录不同，复制 `.env.example` 为 `.env` 后调整：

```powershell
Copy-Item .env.example .env
```

```env
OCR_MODEL_ROOT=D:\models\rapidocr
OCR_DET_MODEL_PATH=ch_PP-OCRv4_det_infer.onnx
OCR_CLS_MODEL_PATH=ch_ppocr_mobile_v2.0_cls_infer.onnx
OCR_REC_MODEL_PATH=ch_PP-OCRv4_rec_infer.onnx
OCR_REC_KEYS_PATH=ppocr_keys_v1.txt
```

如果只想临时开发、允许 RapidOCR 自己处理默认模型路径，可设置：

```env
OCR_REQUIRE_LOCAL_MODELS=false
```

生产环境建议保持 `true`。

## 启动 API 服务

```powershell
local-rapidocr-api
```

或直接用 Uvicorn：

```powershell
uvicorn --app-dir src local_rapidocr_api.api:app --host 0.0.0.0 --port 9005
```

如果已经通过 `pip install -e .` 安装了当前项目，也可以省略 `--app-dir src`。

健康检查：

```bash
curl http://localhost:9005/health
```

OCR 调用：

```bash
curl -F "image_file=@tests/test.png" http://localhost:9005/ocr
```

在线图片 URL 调用：

```bash
curl -F "image_file=https://www.dongao.com/shuiwushi/UploadFiles_1713/201405/2014052814233169.jpg" http://localhost:9005/ocr
```

也可以使用更明确的字段名：

```bash
curl -F "image_url=https://www.dongao.com/shuiwushi/UploadFiles_1713/201405/2014052814233169.jpg" http://localhost:9005/ocr
```

如需检查识别框位置和文本内容，可请求返回白色背景的 SVG 可视化结果：

```bash
curl -F "image_file=@tests/test.png" -F "return_visualization=true" http://localhost:9005/ocr
```

可选表单参数：

- `image_file`: 上传图片文件，或兼容传入 `http/https` 图片 URL。
- `image_url`: `http/https` 图片 URL；与 `image_file` 二选一。
- `use_det`: 是否检测文本框。
- `use_cls`: 是否启用方向分类。
- `use_rec`: 是否识别文本。
- `return_word_box`: 是否返回字级坐标。
- `return_visualization`: 是否在 JSON 中返回白底 SVG 可视化结果，默认 `false`。

返回示例：

```json
{
  "text": "识别出的全文",
  "lines": [
    {
      "text": "识别出的行文本",
      "score": 0.998,
      "box": [[0, 0], [100, 0], [100, 30], [0, 30]],
      "words": null
    }
  ],
  "elapse": 0.35,
  "elapse_list": [0.1, 0.02, 0.23],
  "line_count": 1,
  "visualization": null
}
```

当 `return_visualization=true` 时，`visualization` 字段示例：

```json
{
  "mime_type": "image/svg+xml",
  "data": "<svg ...>...</svg>",
  "width": 120,
  "height": 50
}
```

## 一步式调试保存

项目根目录提供了临时调试脚本 `ocr_debug_check.py`，输入本地图片路径或在线图片 URL 后，会自动保存带时间戳的完整 JSON 和 SVG 可视化文件到 `ocr_debug_outputs/`。

最方便的方式是直接编辑脚本顶部的硬编码配置：

```python
HARDCODED_SOURCE = "C:\\path\\to\\resume.png"
HARDCODED_MODE = "api"  # api 或 local
HARDCODED_RETURN_VISUALIZATION = True
```

然后直接运行：

```powershell
python .\ocr_debug_check.py
```

调用已启动的 API 服务：

```powershell
python .\ocr_debug_check.py "https://www.dongao.com/shuiwushi/UploadFiles_1713/201405/2014052814233169.jpg"
```

调用本地函数，不经过 HTTP：

```powershell
python .\ocr_debug_check.py "C:\path\to\resume.png" --mode local
```

可选参数：

- `--mode api|local`: 默认 `api`。
- `--api-url`: API 地址，默认 `http://localhost:9005/ocr`。
- `--output-dir`: 输出目录，默认 `ocr_debug_outputs/`。
- `--prefix`: 输出文件名前缀，默认 `ocr`。
- `--no-visualization`: 只保存 JSON，不保存 SVG。

命令行参数会覆盖脚本顶部的硬编码配置。

## 本地函数调用

```python
from local_rapidocr_api import recognize_file

result = recognize_file("invoice.png")
print(result.text)
print(result.model_dump())
```

运行示例：

```powershell
python examples/local_call.py invoice.png
```

也可以复用服务对象，避免重复加载模型：

```python
from local_rapidocr_api import get_ocr_service

service = get_ocr_service()
result = service.recognize_file("invoice.png", return_word_box=True)
```

## Docker 迁移

当前仓库已经提供 `Dockerfile`，模型目录通过 volume 挂载：

```bash
docker build -t local-rapidocr-api .
docker run --rm -p 9005:9005 \
  -v /absolute/path/to/models:/models \
  -e OCR_MODEL_ROOT=/models \
  local-rapidocr-api
```

Windows PowerShell 示例：

```powershell
docker run --rm -p 9005:9005 `
  -v D:\models\rapidocr:/models `
  -e OCR_MODEL_ROOT=/models `
  local-rapidocr-api
```

## 配置项

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `OCR_HOST` | `0.0.0.0` | API 监听地址 |
| `OCR_PORT` | `9005` | API 端口 |
| `OCR_WORKERS` | `1` | Uvicorn worker 数 |
| `OCR_MODEL_ROOT` | `models` | 模型根目录 |
| `OCR_DET_MODEL_PATH` | `ch_PP-OCRv4_det_infer.onnx` | 检测模型路径 |
| `OCR_CLS_MODEL_PATH` | `ch_ppocr_mobile_v2.0_cls_infer.onnx` | 方向分类模型路径 |
| `OCR_REC_MODEL_PATH` | `ch_PP-OCRv4_rec_infer.onnx` | 识别模型路径 |
| `OCR_REC_KEYS_PATH` | `ppocr_keys_v1.txt` | 识别字典路径 |
| `OCR_REQUIRE_LOCAL_MODELS` | `true` | 启动时强制检查本地模型 |
| `OCR_TEXT_SCORE` | `0.5` | 文本置信度阈值 |
| `OCR_MAX_UPLOAD_MB` | `20` | 上传和在线图片下载大小限制 |
| `OCR_REMOTE_IMAGE_TIMEOUT_SECONDS` | `10` | 在线图片下载超时时间 |
| `OCR_EXTRA_RAPIDOCR_PARAMS` | `{}` | 透传 RapidOCR 参数 JSON |

示例：

```env
OCR_EXTRA_RAPIDOCR_PARAMS={"Det.engine_type":"onnxruntime","Rec.lang_type":"ch"}
```

## 模型下载辅助脚本

脚本不内置模型下载地址，避免地址变更后误导。请从 RapidOCR 官方模型列表复制 URL：

```bash
python scripts/download_models.py \
  --det-url "https://..." \
  --cls-url "https://..." \
  --rec-url "https://..."
```

## 注意事项

- 模型文件通常较大，默认被 `.gitignore` 排除。
- `OCR_REQUIRE_LOCAL_MODELS=true` 时，缺少任一启用模型会导致服务启动失败。
- 在线图片 URL 只支持 `http/https`，服务端会主动访问该地址；请仅在可信网络环境中开启对外服务。
- 多 worker 会让每个进程各加载一份模型；显存或内存紧张时建议先使用 `OCR_WORKERS=1`。
- 如果未来切换 OpenVINO、Paddle、TensorRT 等后端，优先通过 `OCR_EXTRA_RAPIDOCR_PARAMS` 透传 RapidOCR 参数，再按需要扩展 `Settings`。
