# Media Transcription Pipeline

這個專案把 YouTube 影片下載為 MP3、把 MP4 轉為 MP3，並接上語音辨識流程，所有輸出都會放在同一個帶時間戳的父目錄下。

## 特色
- 支援 YouTube 連結：下載音訊後自動轉錄
- 支援單一 MP3 / MP4 檔案
- 支援資料夾批次處理，會依序處理其中的 MP3 / MP4 檔案
- 支援「批次處理子資料夾」：預設會遞迴搜尋下層子資料夾中的媒體檔案
- 同一次批次處理會共用同一個時間戳父目錄，並為每個來源建立自己的輸出子目錄
- 每個來源會輸出到：
  - `<output-root>/<YYYY-MM-DD-HH-MM-SS>/<來源名稱>/`
  - 其中包含：
    - `source/`：原始來源檔案或網址紀錄
    - `audio/`：轉換後的 MP3 音訊
    - `transcripts/`：字幕、純文字與 JSON 輸出

## 使用方式

### 0. Pre-processing
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 1. 下載 YouTube 影片並轉錄
```bash
python3 pipeline.py "https://www.youtube.com/watch?v=..."
```

### 2. 處理單一檔案
```bash
python3 pipeline.py /path/to/example.mp4
python3 pipeline.py /path/to/example.mp3
```

### 3. 批次處理資料夾
```bash
python3 pipeline.py --input-dir /path/to/input-folder
```

### 4. 只處理最上層資料夾，不搜尋子資料夾
```bash
python3 pipeline.py --input-dir /path/to/input-folder --no-recursive
```

### 5. 使用 help 查詢完整使用方式
```bash
python3 pipeline.py --help
```

## 參數
- `--input-dir`：指定要批次處理的資料夾
- `--output-root`：指定輸出根目錄，預設為專案內的 output/
- `--model`：Whisper 模型名稱，例如 small、medium、large-v3-turbo
- `--device`：cuda 或 cpu
- `--compute-type`：float16、int8_float16、int8
- `--language`：zh、en、ja、auto
- `--recursive` / `--no-recursive`：是否遞迴搜尋子資料夾；預設為啟用

## 已支援的輸入
- YouTube 影片網址
- 單一 `.mp3` 檔案
- 單一 `.mp4` 檔案
- 包含 `.mp3` / `.mp4` 的資料夾

## 已支援的輸出
- 原始來源檔案或網址紀錄：`source/`
- 轉換後的 MP3：`audio/`
- 轉錄結果與字幕檔：`transcripts/`
