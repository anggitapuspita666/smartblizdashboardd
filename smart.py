"""
SmartBiz Analytics Surakarta v2.0
Platform Analisis & Rekomendasi Peluang Bisnis UMKM – Kota Surakarta
"""

import streamlit as st
import pandas as pd
import folium
from folium.plugins import HeatMap, MarkerCluster
from streamlit_folium import st_folium
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
import os
import hashlib
import io
import json
import base64
import requests

try:
    import qrcode
    from PIL import Image as PILImage
    QRCODE_AVAILABLE = True
except ImportError:
    QRCODE_AVAILABLE = False

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="SmartBiz Analytics – Surakarta",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# GLOBAL STYLES
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;900&display=swap');
:root {
    --electric-blue : #3ABEF9;
    --neon-mint     : #A7FF83;
    --coral-red     : #FF6B6B;
    --deep-charcoal : #1E1E2E;
    --surface       : #181825;
    --card-bg       : #24273A;
    --text-primary  : #CDD6F4;
    --text-muted    : #7F849C;
    --border        : #313244;
    --amber         : #FFD700;
}
html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
    background-color: var(--surface);
    color: var(--text-primary);
}
section[data-testid="stSidebar"] {
    background-color: var(--deep-charcoal) !important;
    border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"] * { color: var(--text-primary) !important; }
.main .block-container { background-color: var(--surface); padding-top: 1.5rem; max-width: 100%; }

/* Tambahan CSS dipersingkat untuk performa, mengambil dari kodemu sebelumnya */
.metric-card {
    background: var(--card-bg); border: 1px solid var(--border);
    border-radius: 16px; padding: 1.25rem 1.5rem;
    text-align: center; position: relative; overflow: hidden;
}
.metric-card::before {
    content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: linear-gradient(90deg, var(--electric-blue), var(--neon-mint));
}
.metric-card .label { font-size: 0.7rem; font-weight: 700; color: var(--text-muted); margin-bottom: 0.4rem; }
.metric-card .value { font-size: 1.8rem; font-weight: 900; line-height: 1.1; }
.metric-card .sub { font-size: 0.72rem; color: var(--text-muted); margin-top: 0.3rem; }
.value-blue  { color: var(--electric-blue); }
.value-mint  { color: var(--neon-mint); }
.value-coral { color: var(--coral-red); }

.section-header {
    font-size: 0.8rem; font-weight: 700; letter-spacing: 0.12em;
    text-transform: uppercase; color: var(--electric-blue);
    margin: 1.5rem 0 0.75rem; border-bottom: 1px solid var(--border); padding-bottom: 0.5rem;
}

div[data-testid="stButton"] > button {
    background: linear-gradient(135deg, var(--electric-blue), #1E8FCC) !important;
    color: #0D0D1A !important; font-weight: 700 !important;
    border-radius: 10px !important; border: none !important;
}

/* ── AUTH PAGES ── */
.auth-container {
    max-width: 440px; margin: 3rem auto; padding: 2.5rem;
    background: var(--card-bg); border: 1px solid var(--border);
    border-radius: 24px; text-align: center;
}
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# MIDTRANS API CONFIGURATION
# ─────────────────────────────────────────────
# TODO: Ganti dengan Server Key dari dashboard Midtrans Sandbox-mu nanti
MIDTRANS_SERVER_KEY = "SB-Mid-server-YOUR_KEY_DI_SINI"
AUTH_STRING = base64.b64encode(f"{MIDTRANS_SERVER_KEY}:".encode()).decode()

def create_midtrans_payment(username, harga=99000):
    url = "https://app.sandbox.midtrans.com/snap/v1/transactions"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Basic {AUTH_STRING}"
    }
    payload = {
        "transaction_details": {
            "order_id": f"SMARTBIZ-{username}-{np.random.randint(10000, 99999)}",
            "gross_amount": harga
        },
        "customer_details": {
            "first_name": username
        }
    }
    try:
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 201:
            return response.json()["redirect_url"]
    except Exception as e:
        return None
    return None

# ─────────────────────────────────────────────
# AUTH – SESSION STATE & DB INIT
# ─────────────────────────────────────────────
def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

_USERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smartbiz_users.json")

def _load_users() -> dict:
    if os.path.exists(_USERS_FILE):
        with open(_USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def _save_users(users: dict) -> None:
    with open(_USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

for _k, _v in [("authenticated", False), ("username", ""), ("paid", False), ("page", "login"), ("auth_msg", ("", "")), ("analysis_run", False), ("active_biz", None), ("active_kec", None), ("active_kel", None), ("active_skenario", None), ("active_tahun", None)]:
    if _k not in st.session_state: st.session_state[_k] = _v

# ─────────────────────────────────────────────
# AUTH – PAGE: LOGIN
# ─────────────────────────────────────────────
def page_login():
    col_c = st.columns([1, 2, 1])[1]
    with col_c:
        st.markdown('<div class="auth-container"><h2>🏙️ SmartBiz Analytics</h2><p>SURAKARTA · UMKM INTELLIGENCE</p></div>', unsafe_allow_html=True)
        
        tab_login, tab_reg = st.tabs(["🔑 Masuk", "📝 Daftar Akun"])
        with tab_login:
            uname = st.text_input("Nama Pengguna", key="li_uname")
            upw   = st.text_input("Kata Sandi", key="li_pw", type="password")
            if st.button("🚀 Masuk ke Dashboard", use_container_width=True):
                users = _load_users()
                if uname in users and users[uname]["pw"] == _hash(upw):
                    st.session_state.username = uname
                    st.session_state.authenticated = True
                    st.session_state.paid = users[uname].get("paid", False)
                    st.session_state.page = "dashboard" if st.session_state.paid else "payment"
                    st.rerun()
                else:
                    st.error("Kredensial salah atau akun tidak ditemukan.")
        with tab_reg:
            r_name = st.text_input("Nama Pengguna Baru", key="reg_name")
            r_pw   = st.text_input("Buat Kata Sandi", key="reg_pw", type="password")
            if st.button("✅ Daftar Sekarang", use_container_width=True):
                users = _load_users()
                if r_name not in users:
                    users[r_name] = {"pw": _hash(r_pw), "paid": False}
                    _save_users(users)
                    st.success("Akun berhasil dibuat! Silakan masuk.")
                else:
                    st.error("Nama pengguna sudah terpakai.")

# ─────────────────────────────────────────────
# AUTH – PAGE: PAYMENT (INTEGRASI MIDTRANS)
# ─────────────────────────────────────────────
def page_payment():
    col_c = st.columns([1, 2, 1])[1]
    with col_c:
        uname = st.session_state.username
        st.markdown('<div class="auth-container"><h2>💳 Aktivasi Akses Premium</h2><p>Pembayaran Rp 99.000 untuk akses selamanya</p></div>', unsafe_allow_html=True)
        
        if st.button("🔗 Dapatkan Link Pembayaran Midtrans", use_container_width=True):
            with st.spinner("Menghubungkan ke sistem Midtrans..."):
                payment_url = create_midtrans_payment(uname, 99000)
                if payment_url:
                    st.success("Invoice berhasil dibuat!")
                    st.markdown(f'**[👉 KLIK DI SINI UNTUK MEMBAYAR VIA MIDTRANS]({payment_url})**')
                    st.info("Catatan: Bayar menggunakan metode apa saja di halaman simulasi tersebut.")
                else:
                    st.error("Gagal terhubung ke API Midtrans. Cek koneksi atau Server Key.")
        
        st.markdown("---")
        # Tombol ini khusus untuk presentasi ke dosen jika proses Midtrans memakan waktu saat demo
        st.caption("Tombol di bawah hanya untuk simulasi konfirmasi sistem")
        if st.button("✅ Simulasikan Pembayaran Sukses (Bypass Demo)", use_container_width=True):
            users = _load_users()
            if uname in users:
                users[uname]["paid"] = True
                _save_users(users)
            st.session_state.paid = True
            st.session_state.page = "dashboard"
            st.rerun()

def _do_logout():
    st.session_state.authenticated = False
    st.session_state.username = ""
    st.session_state.paid = False
    st.session_state.page = "login"
    st.rerun()

_page = st.session_state.page
if not st.session_state.authenticated or _page in ("login", "register"):
    page_login()
    st.stop()
elif st.session_state.authenticated and not st.session_state.paid:
    page_payment()
    st.stop()

# ─────────────────────────────────────────────
# DATA LOADING & CONSTANTS
# ─────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def load_data():
    paths = ["SmartBiz_Surakarta_With_Coords.csv", os.path.join(os.path.dirname(__file__), "SmartBiz_Surakarta_With_Coords.csv")]
    for p in paths:
        if os.path.exists(p):
            df = pd.read_csv(p)
            df["Total_UMKM"] = df["Jumlah_UMKM_Kuliner"] + df["Jumlah_UMKM_Jasa"] + df["Jumlah_UMKM_Retail"]
            df["Skor_Peluang"] = (df["Jumlah_Penduduk"] / (df["Total_UMKM"] + 1)).round(2)
            return df
    return None

df_raw = load_data()
if df_raw is None:
    st.error("⚠️ File data `SmartBiz_Surakarta_With_Coords.csv` tidak ditemukan.")
    st.stop()

BUSINESS_INFO = {
    "☕ Coffee Shop": {"col": "Jumlah_Coffee_Shop", "icon": "☕", "label": "Coffee Shop"},
    "🧺 Laundry": {"col": "Jumlah_Laundry", "icon": "🧺", "label": "Laundry"},
    "🍜 Kuliner / Warung Makan": {"col": "Jumlah_UMKM_Kuliner", "icon": "🍜", "label": "Kuliner"},
    "🛒 Retail / Toko": {"col": "Jumlah_UMKM_Retail", "icon": "🛒", "label": "Retail"},
    "🔧 Jasa (Salon/Bengkel/dll)": {"col": "Jumlah_UMKM_Jasa", "icon": "🔧", "label": "Jasa"},
}

# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🏙️ SmartBiz Analytics")
    st.markdown("### 🏪 Jenis Usaha")
    selected_biz = st.selectbox("Pilih jenis usaha:", list(BUSINESS_INFO.keys()))
    biz_info = BUSINESS_INFO[selected_biz]

    st.markdown("### 📍 Filter Wilayah")
    kecamatan_list = sorted(df_raw["Kecamatan"].dropna().unique().tolist())
    selected_kec = st.selectbox("Kecamatan", kecamatan_list)
    kelurahan_list = sorted(df_raw.loc[df_raw["Kecamatan"] == selected_kec, "Kelurahan"].dropna().unique().tolist())
    selected_kel = st.selectbox("Kelurahan", kelurahan_list)
    
    skenario_idx = st.select_slider("Skenario Ekonomi", options=["High Growth", "Normal", "Low Growth"], value="Normal")
    tahun_opts = sorted(df_raw["Tahun"].unique().tolist())
    selected_tahun = st.selectbox("Tahun", tahun_opts, index=len(tahun_opts)-1)

    if st.button("⚡ Analisis & Rekomendasi", use_container_width=True):
        st.session_state.analysis_run = True
        st.session_state.active_biz = selected_biz
        st.session_state.active_kec = selected_kec
        st.session_state.active_kel = selected_kel
        st.session_state.active_skenario = skenario_idx
        st.session_state.active_tahun = selected_tahun
        st.rerun()

    if st.button("🚪 Keluar", use_container_width=True):
        _do_logout()

if not st.session_state.analysis_run:
    st.info("📍 **Pilih filter di sidebar dan klik '⚡ Analisis & Rekomendasi' untuk memulai.**")
    st.stop()

# Set aktif variabel dari session
selected_biz = st.session_state.active_biz
selected_kec = st.session_state.active_kec
selected_kel = st.session_state.active_kel
skenario_idx = st.session_state.active_skenario
selected_tahun = st.session_state.active_tahun
biz_info = BUSINESS_INFO[selected_biz]
biz_col = biz_info["col"]

df_map = df_raw[(df_raw["Skenario_Ekonomi"] == skenario_idx) & (df_raw["Tahun"] == selected_tahun)].copy()
df_map["Skor_Bisnis"] = (df_map["Jumlah_Penduduk"] / (df_map[biz_col] + 1)).round(2)
df_kec = df_map[df_map["Kecamatan"] == selected_kec].copy()
df_kel = df_kec[df_kec["Kelurahan"] == selected_kel].copy()

# ─────────────────────────────────────────────
# MAIN DASHBOARD CONTENT
# ─────────────────────────────────────────────
st.title(f"Dashboard Analisis: {biz_info['label']} di {selected_kec}")

if not df_kel.empty:
    c1, c2, c3 = st.columns(3)
    c1.metric("👥 Penduduk", f"{int(df_kel['Jumlah_Penduduk'].mean()):,}")
    c2.metric("🏪 Total UMKM Area", int(df_kel['Total_UMKM'].mean()))
    c3.metric(f"🎯 Pesaing {biz_info['label']}", int(df_kel[biz_col].mean()))

# ─────────────────────────────────────────────
# FITUR AI KONSULTAN (NARASI OTOMATIS)
# ─────────────────────────────────────────────
def tampilkan_narasi_umkm(df_filtered, biz_label, column_biz):
    if df_filtered.empty: return
    
    skor_col = "Skor_Bisnis" if "Skor_Bisnis" in df_filtered.columns else "Skor_Peluang"
    top_row = df_filtered.sort_values(skor_col, ascending=False).reset_index(drop=True).iloc[0]
    
    st.markdown("### 💡 Panduan & Rekomendasi Hasil Analisis")
    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #24273A 0%, #1E1E2E 100%); 
                border-left: 5px solid #3ABEF9; padding: 1.5rem; border-radius: 12px; border: 1px solid #313244;">
        <h4 style="color: #3ABEF9; margin-top: 0;">🚀 Rekomendasi Konsultan SmartBiz:</h4>
        <p style="color: #CDD6F4;">
            Halo Calon Pengusaha! Berdasarkan data terbaru, jika Anda ingin membuka usaha <b>{biz_label}</b>, 
            lokasi yang <b>paling direkomendasikan</b> di area ini adalah <b>Kelurahan {top_row['Kelurahan']}, Kecamatan {top_row['Kecamatan']}</b>.
        </p>
        <p style="color: #A7FF83; font-weight: bold;">Mengapa Wilayah Ini Bagus?</p>
        <ul>
            <li><span style="color:#CDD6F4">Pelanggan Potensial Melimpah: dihuni oleh <b>{top_row['Jumlah_Penduduk']:,} jiwa</b>.</span></li>
            <li><span style="color:#CDD6F4">Persaingan Longgar: baru ada <b>{int(top_row.get(column_biz, 0))} kompetitor</b>. Peluang Anda sangat terbuka!</span></li>
        </ul>
        <p style="color: #FFD700;">💡 <b>Saran Aksi:</b> Lakukan survei ruko fisik di sekitar area Kelurahan {top_row['Kelurahan']}.</p>
    </div>
    """, unsafe_allow_html=True)

# Panggil fungsi narasi sebelum tabel agar mudah dipahami orang awam
tampilkan_narasi_umkm(df_map, biz_info['label'], biz_col)

# ─────────────────────────────────────────────
# TABEL DATA
# ─────────────────────────────────────────────
with st.expander("📋 Lihat Tabel Data Lengkap", expanded=True):
    display_cols = ["Kelurahan", "Kecamatan", "Jumlah_Penduduk", "Total_UMKM", biz_col, "Skor_Bisnis"]
    existing_cols = [c for c in display_cols if c in df_map.columns]
    df_show = df_map[existing_cols].sort_values("Skor_Bisnis", ascending=False).reset_index(drop=True)
    df_show.index = df_show.index + 1
    st.dataframe(df_show, use_container_width=True)