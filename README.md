# AI History View (百年歷史地圖檢視器)

這是一個基於 Streamlit 開發的網頁應用程式，能夠讓使用者透過現今的地圖選擇目標位置，並且互動式地疊加並瀏覽中央研究院 GIS 中心所提供的百年歷史地圖圖磚服務（WMTS）。

本專案經過改良，捨棄了早期容易卡頓的手動 5x5 地圖圖片拼接，改以原生的互動式 Folium 網路地圖作為圖層疊加，提供了流暢的使用者體驗。不論是現代地圖或歷史地圖中任何對地圖中心位置的操作（拖曳、縮放），都會同步更新兩邊的視野。

## 功能特色
- **現代/歷史地圖雙向互動**：在第一頁「現代地圖」與第二頁「歷史圖層」的任何平移、縮放，都會完美保留並同步經緯度座標。
- **動態獲取百年圖層清單**：動態讀取中研院 GIS 中心的 Capability XML 即時顯示上百種有用的歷史圖層供選擇。
- **無縫圖層載入 (TileLayer)**：地圖圖磚使用原生 Browser 載入，操作體驗滑順零卡頓。
- **環境變數擴充性支援**：已內建 `python-dotenv` `.env` 初始化支援，未來若需要加入 AI 功能或需要 Key 可以直接取用。

## 系統需求與安裝設定

推薦使用 Conda 環境來建立與執行此專案，以確保套件相依性的乾淨與穩定。

### 1. 建立 Conda 環境
開啟終端機，執行以下指令建立新的虛擬環境：
```bash
conda create -n ai-history-view python=3.10
conda activate ai-history-view
```

### 2. 安裝套件
透過 `requirements.txt` 一次安裝好所有的必要依賴模組：
```bash
pip install -r requirements.txt
```

### 3. 設定環境變數 (.env)
如果在未來打算加入進階 API (如 Google Gemini, OpenAI 等) 可於專案根目錄中新增一個 `.env` 檔案。（預設不用填寫即可運作）
```env
# 在這個檔案內加入您的環境變數，例如：
# GEMINI_API_KEY="your_api_key_here"
```

## 使用方式

本身專案提供兩種執行方式：

### 1. 一般本機執行 (Local)
如果您只需要在自己的電腦上觀看，於終端機內輸入：
```bash
streamlit run app.py
```
執行後請至瀏覽器開啟 `http://localhost:8501/`。

### 2. 外網遠端分享 (Ngrok)
有時候您可能要把這個歷史地圖應用外連分享出去給別人看。本專案提供了一鍵分享腳本協助您建立安全的 ngrok 隧道。
1. 若您沒有 `.env`，請複製專案內的 `.env.example` 並更名為 `.env`。
2. 於 [ngrok](https://ngrok.com/) 註冊並取得您的 AuthToken。
3. 在 `.env` 檔案中填寫 `NGROK_AUTHTOKEN="您的Token"`。
4. 執行啟動腳本：
```bash
python run.py
```
這支腳本會在背景啟動 Streamlit，同時建立 Ngrok 連線。終端機會顯示分享連結（例如 `https://xxxx.ngrok-free.app`），您可以將此網址複製分享給任何人！
