import streamlit as st
import folium
from streamlit_folium import st_folium
import requests
import math
import xml.etree.ElementTree as ET
from io import BytesIO
from PIL import Image

st.set_page_config(page_title="百年歷史圖磚擷取器", layout="wide")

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

def fetch_and_stitch(layer_id, img_format, z, center_x, center_y, grid=5):
    offset = grid // 2
    canvas_size = grid * 256
    stitched_image = Image.new('RGB', (canvas_size, canvas_size), (240, 240, 240))
    
    total_tiles = grid * grid
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    count = 0
    for i, dy in enumerate(range(-offset, offset + 1)):
        for j, dx in enumerate(range(-offset, offset + 1)):
            cx = center_x + dx
            cy = center_y + dy
            
            # 使用我們動態解析出的格式 (jpg 或 png)
            url = f"https://gis.sinica.edu.tw/tileserver/file-exists.php?img={layer_id}-{img_format}-{z}-{cx}-{cy}"
            status_text.text(f"正在下載並拼接圖磚 ({count+1}/{total_tiles})...")
            
            try:
                res = requests.get(url, timeout=5)
                # 排除過小的錯誤圖片或空白圖
                if res.status_code == 200 and len(res.content) > 1000:
                    tile_img = Image.open(BytesIO(res.content))
                    # 如果是含有透明度的 PNG，需要處理 alpha 通道再貼上
                    if tile_img.mode in ('RGBA', 'LA') or (tile_img.mode == 'P' and 'transparency' in tile_img.info):
                        tile_img = tile_img.convert('RGBA')
                        stitched_image.paste(tile_img, (j * 256, i * 256), tile_img)
                    else:
                        stitched_image.paste(tile_img, (j * 256, i * 256))
            except Exception as e:
                pass
                
            count += 1
            progress_bar.progress(count / total_tiles)
            
    status_text.empty()
    progress_bar.empty()
    return stitched_image

# --- 左側選單 ---
st.sidebar.header("⚙️ 抓取參數設定")

# 呼叫函數取得動態圖層清單
available_layers = get_layer_list()

if not available_layers:
     st.sidebar.error("查無圖層資料，請檢查網路或伺服器狀態。")
else:
    # 讓使用者從下拉選單選擇 (預設選第一個，你也可以用 index 參數調整)
    layer_display_name = st.sidebar.selectbox("📂 選擇歷史圖層", list(available_layers.keys()))
    selected_layer_info = available_layers[layer_display_name]
    layer_id = selected_layer_info['id']
    layer_format = selected_layer_info['format']
    
    st.sidebar.caption(f"🔧 圖層 ID: `{layer_id}` | 格式: `{layer_format}`")

zoom = st.sidebar.slider("🔍 縮放層級 (Zoom, Z)", min_value=10, max_value=18, value=15)
fetch_btn = st.sidebar.button("🚀 抓取 5x5 拼接地圖", type="primary")

# --- 右側主畫面 ---
st.title("🗺️ 臺灣歷史圖磚檢視器 (動態圖層版)")
tab1, tab2 = st.tabs(["📍 現代地圖選點", "📜 歷史圖磚預覽"])

with tab1:
    st.markdown("請拖曳下方地圖，系統會自動擷取**畫面中心點**的經緯度！")
    
    m = folium.Map(location=[25.118, 121.530], zoom_start=14)
    map_data = st_folium(m, width=800, height=450)

    if map_data and map_data.get("center"):
        lat = map_data["center"]["lat"]
        lng = map_data["center"]["lng"]
    else:
        lat, lng = 25.118, 121.530
        
    st.info(f"**目前中心座標**：緯度 {lat:.5f}, 經度 {lng:.5f}")

with tab2:
    if fetch_btn:
        z, x, y = deg2num(lat, lng, zoom)
        
        st.write(f"🎯 **中心網格**：Z={zoom}, X={x}, Y={y} (將往外擴展抓取 5x5 範圍)")
        
        stitched_result = fetch_and_stitch(layer_id, layer_format, z, x, y, grid=5)
        
        st.image(stitched_result, caption=f"{layer_display_name} (Z:{zoom} X:{x} Y:{y})", use_container_width=True)
    else:
        st.info("👈 請先在左側調整參數，然後點擊「抓取 5x5 拼接地圖」")