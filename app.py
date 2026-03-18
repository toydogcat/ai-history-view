import streamlit as st
import folium
from streamlit_folium import st_folium
import requests
import math
import xml.etree.ElementTree as ET
from dotenv import load_dotenv
import os

# 載入 .env 變數 (供未來擴充或是設定檔使用)
load_dotenv()

st.set_page_config(page_title="百年歷史地圖檢視器", layout="wide")

def deg2num(lat_deg, lon_deg, zoom):
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return (zoom, xtile, ytile)

# 抓取並解析 WMTS 的 Capabilities 取得真實清單
@st.cache_data(ttl=86400) # 快取一天，不用每次重整都去抓 XML
def get_layer_list():
    url = "https://gis.sinica.edu.tw/tileserver/wmts?SERVICE=WMTS&REQUEST=GetCapabilities"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        
        # 由於 XML 帶有 namespace，我們需要處理它
        root = ET.fromstring(response.content)
        ns = {'ows': 'http://www.opengis.net/ows/1.1',
              'wmts': 'http://www.opengis.net/wmts/1.0'}
        
        layers_info = {}
        # 尋找所有的 Layer 節點
        for layer in root.findall('.//wmts:Layer', ns):
            identifier_node = layer.find('ows:Identifier', ns)
            format_node = layer.find('wmts:Format', ns)
            
            if identifier_node is not None and format_node is not None:
                layer_id = identifier_node.text
                img_format = format_node.text.split('/')[-1] # e.g. "image/png" -> "png"
                
                # 有些圖層還有 Title (中文名稱)，有的只有 Identifier
                title_node = layer.find('ows:Title', ns)
                title = title_node.text if title_node is not None else layer_id
                
                # 將結果存入字典，格式為 "中文名稱 (ID)": {"id": "...", "format": "..."}
                display_name = f"{title} ({layer_id})"
                layers_info[display_name] = {"id": layer_id, "format": img_format}
                
        return layers_info
    except Exception as e:
        st.error(f"無法取得圖層清單: {e}")
        # 如果抓取失敗，提供一個備用的 fallback 列表
        return {
            "1904年 日治臺灣堡圖 (JM20K_1904)": {"id": "JM20K_1904", "format": "jpg"},
            "1944年 美軍繪製台灣城市地圖 (AM25K_1944A)": {"id": "AM25K_1944A", "format": "png"}
        }

# 初始化 session state 以便在多個 Tab 中保持座標同步
if 'lat' not in st.session_state:
    st.session_state.lat = 25.118
if 'lng' not in st.session_state:
    st.session_state.lng = 121.530
if 'zoom' not in st.session_state:
    st.session_state.zoom = 14

# --- 左側選單 ---
st.sidebar.header("⚙️ 檢視參數設定")

# 呼叫函數取得動態圖層清單
available_layers = get_layer_list()

if not available_layers:
     st.sidebar.error("查無圖層資料，請檢查網路或伺服器狀態。")
else:
    # 讓使用者從下拉選單選擇 
    layer_display_name = st.sidebar.selectbox("📂 選擇歷史圖層", list(available_layers.keys()))
    selected_layer_info = available_layers[layer_display_name]
    layer_id = selected_layer_info['id']
    layer_format = selected_layer_info['format']
    
    st.sidebar.caption(f"🔧 圖層 ID: `{layer_id}` | 格式: `{layer_format}`")

# 這裡的 zoom 滑桿讓使用者設定初始觀察等級
st.session_state.zoom = st.sidebar.slider("🔍 初始縮放層級 (Zoom, Z)", min_value=10, max_value=18, value=st.session_state.zoom)

# --- 右側主畫面 ---
st.title("🗺️ 臺灣歷史地圖檢視器 (互動版)")
tab1, tab2 = st.tabs(["📍 現代地圖選點", "📜 歷史圖層預覽 (互動地圖)"])

with tab1:
    st.markdown("請拖曳下方現代地圖，系統會自動儲存**畫面中心點**的經緯度！")
    
    m_modern = folium.Map(location=[st.session_state.lat, st.session_state.lng], zoom_start=st.session_state.zoom)
    map_data = st_folium(m_modern, use_container_width=True, height=600, key="modern_map")

    # 若地圖被拖曳，更新 Session 的中心座標與 Zoom
    if map_data and map_data.get("center"):
        st.session_state.lat = map_data["center"]["lat"]
        st.session_state.lng = map_data["center"]["lng"]
        if map_data.get("zoom"):
            st.session_state.zoom = map_data["zoom"]
        
    st.info(f"**現代地圖目前中心座標**：緯度 {st.session_state.lat:.5f}, 經度 {st.session_state.lng:.5f}")

with tab2:
    st.markdown(f"目前顯示圖層：**{layer_display_name}**。您可以在此歷史地圖上隨意拖曳、縮放。")
    
    m_hist = folium.Map(location=[st.session_state.lat, st.session_state.lng], zoom_start=st.session_state.zoom)
    
    # 歷史圖磚 URL 模板
    tiles_url = f"https://gis.sinica.edu.tw/tileserver/file-exists.php?img={layer_id}-{layer_format}-{{z}}-{{x}}-{{y}}"
    
    folium.TileLayer(
        tiles=tiles_url,
        attr="中央研究院GIS中心",
        name="Historical Layer",
        overlay=True,
        control=False
    ).add_to(m_hist)
    
    hist_map_data = st_folium(m_hist, use_container_width=True, height=600, key="hist_map")
    
    # 若在歷史地圖上拖曳，也能更新 Session 的中心座標與 Zoom
    if hist_map_data and hist_map_data.get("center"):
        st.session_state.lat = hist_map_data["center"]["lat"]
        st.session_state.lng = hist_map_data["center"]["lng"]
        if hist_map_data.get("zoom"):
            st.session_state.zoom = hist_map_data["zoom"]
            
    st.info(f"**歷史地圖目前中心座標**：緯度 {st.session_state.lat:.5f}, 經度 {st.session_state.lng:.5f}")
    
    z, x, y = deg2num(st.session_state.lat, st.session_state.lng, st.session_state.zoom)
    st.write(f"🎯 **目前中心網格座標**：Z={st.session_state.zoom}, X={x}, Y={y}")