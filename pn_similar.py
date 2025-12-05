import time
import pandas as pd
from datetime import datetime
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import streamlit as st
from fuzzywuzzy import fuzz

# ========== SETUP SELENIUM ==========
def scrape_data(url, nama_pihak_list, tanggal_mulai, tanggal_akhir, max_pages=50, court_name=None):
    chromedriver_path = r'C:\Users\Muhammad Fahri Hamdi\webscrap\chromedriver.exe'

    options = webdriver.ChromeOptions()
    options.add_argument('--headless=new')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--log-level=3')
    options.add_experimental_option('excludeSwitches', ['enable-logging'])

    driver = webdriver.Chrome(service=Service(chromedriver_path), options=options)
    driver.get(url)

    wait = WebDriverWait(driver, 5)
    wait.until(EC.presence_of_element_located((By.ID, 'tablePerkaraAll')))

    data = []
    page = 1
    print(f"Lokasi Pengadilan: {court_name}")

    while page <= max_pages:
        print(f"📄 Memproses halaman {page}...")
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        table = soup.find('table', id='tablePerkaraAll')

        if not table:
            print("⚠️ Tabel tidak ditemukan di halaman ini.")
            break

        rows = table.find_all('tr')[1:]

        for row in rows:
            cells = row.find_all('td')
            if len(cells) >= 7:
                tgl_register = cells[2].text.strip()
                try:
                    tanggal = datetime.strptime(tgl_register, '%d %b %Y')
                    if tanggal_mulai <= tanggal <= tanggal_akhir:
                        no_perkara = cells[1].text.strip()
                        klasifikasi = cells[3].text.strip()
                        pihak = cells[4].text.strip()
                        status = cells[5].text.strip()
                        lama = cells[6].text.strip()
                        link = cells[7].find('a')['href'] if len(cells) > 7 and cells[7].find('a') else ''

                        if not nama_pihak_list:
                            data.append([no_perkara, tgl_register, klasifikasi, pihak, status, lama, link, ""])
                        else:
                            for nama in nama_pihak_list:
                                if nama.lower().strip() in pihak.lower():
                                    data.append([no_perkara, tgl_register, klasifikasi, pihak, status, lama, link, "Exact"])
                except Exception as e:
                    print(f"Error parsing: {tgl_register} — {e}")

        try:
            next_button = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//a[contains(text(),'Next') or contains(text(),'»')]"))
            )
            driver.execute_script("arguments[0].click();", next_button)
            page += 1
            time.sleep(1)
        except:
            break

    driver.quit()

    columns = ['No Perkara', 'Tanggal Register', 'Klasifikasi Perkara',
               'Para Pihak', 'Status Perkara', 'Lama Proses', 'Link', 'Matching Method']

    df = pd.DataFrame(data, columns=columns)

    if not df.empty:
        df['Tanggal Register'] = pd.to_datetime(df['Tanggal Register'], format='%d %b %Y')
        df = df.sort_values('Tanggal Register', ascending=True)
        df.index = range(1, len(df) + 1)
    return df



# ========== STREAMLIT APP ==========
st.set_page_config(page_title="Scraping Data Perkara SIPP", layout="wide")
st.title("📄 Data Perkara PN")

# Input
# daerah_options = {
#     "PN Surabaya": "https://sipp.pn-surabayakota.go.id/list_perkara",
#     "PN Serang": "https://sipp.pn-serang.go.id/list_perkara",
#     "PN Semarang": "https://sipp.pa-semarang.go.id/list_perkara",
#     "PN Jakarta": "https://sipp.ptun-jakarta.go.id/list_perkara"
# }

daerah_options = pd.read_csv(r'C:\Users\Muhammad Fahri Hamdi\webscrap\webscrap.csv',sep=';')

if "selected_courts" not in st.session_state:
    st.session_state.selected_courts = []

selected_courts = st.multiselect(
    "Pilih Lokasi Pengadilan (bisa lebih dari satu)",
    options=daerah_options['Data Perkara PN'].tolist(),
    default=st.session_state.selected_courts
)
st.session_state.selected_courts = selected_courts

# Nama pihak
if "nama_pihak_list" not in st.session_state:
    st.session_state.nama_pihak_list = []

def _add_nama_pihak():
    val = st.session_state.get("nama_baru", "").strip()
    if val and val not in st.session_state.nama_pihak_list:
        st.session_state.nama_pihak_list.append(val)
    st.session_state["nama_baru"] = ""

st.subheader("🔍 Cari Nama Pihak")
st.text_input(
    "Masukkan Nama Pihak (ketik lalu Enter)",
    key="nama_baru",
    on_change=_add_nama_pihak
)

if st.session_state.nama_pihak_list:
    st.write("📌 Daftar Nama Pihak yang Dicari: ")
    for idx, nama in enumerate(st.session_state.nama_pihak_list):
        col1, col2 = st.columns([4,1])
        with col1:
            st.write(f"- {nama}")
        with col2:
            if st.button("❌", key=f"remove_{idx}"):
                st.session_state.nama_pihak_list.pop(idx)
                st.rerun()
else:
    st.info("Belum ada nama pihak yang dimasukkan.")

# Tanggal dan jumlah halaman
col_mulai, col_akhir = st.columns(2)
with col_mulai:
    tanggal_mulai = st.date_input("Tanggal Mulai", datetime(2025, 6, 1))
with col_akhir:
    tanggal_akhir = st.date_input("Tanggal Akhir", datetime(2025, 7, 31))

max_pages = st.slider("Jumlah Halaman Maksimal yang Diproses", min_value=1, max_value=100, value=50)

use_ai = st.checkbox("Gunakan AI Matching (Fuzzy)")
threshold = 80
if use_ai:
    threshold = st.slider("Threshold Similarity (%)", 0, 100, 80)

execute = st.button("🔍 Submit")

# Eksekusi scraping
if execute:
    if not st.session_state.selected_courts:
        st.warning("⚠️ Harap pilih minimal satu lokasi pengadilan.")
    else:
        progress_text = "🔄 Mengambil data dari semua lokasi..."
        progress_bar = st.progress(0, text=progress_text)

        all_data = pd.DataFrame()
        for idx, court_name in enumerate(st.session_state.selected_courts, start=1):
            try:
                selected_url = daerah_options[
                    daerah_options['Data Perkara PN'] == court_name
                ]['Select url'].values[0]

                df = scrape_data(
                    url=selected_url,
                    nama_pihak_list=st.session_state.nama_pihak_list,
                    tanggal_mulai=pd.to_datetime(tanggal_mulai),
                    tanggal_akhir=pd.to_datetime(tanggal_akhir),
                    max_pages=max_pages,
                    court_name=court_name
                )

                if not df.empty:
                    df.insert(0, "Pengadilan", court_name)
                    all_data = pd.concat([all_data, df], ignore_index=True)

                if use_ai and not all_data.empty:
                    filtered_data = []
                    for _, row in all_data.iterrows():
                        pihak = row['Para Pihak'].lower()
                        for nama in st.session_state.nama_pihak_list:
                            similarity = fuzz.token_set_ratio(nama.lower(), pihak)
                            if similarity >= threshold:
                                row['Matching Method'] = f"Fuzzy ({similarity}%)"
                                filtered_data.append(row)
                                break
                    all_data = pd.DataFrame(filtered_data, columns=all_data.columns)

            except Exception as e:
                st.error(f"❌ Gagal mengambil data dari {court_name}: {e}")
            progress_bar.progress(idx / len(st.session_state.selected_courts), text=progress_text)

        progress_bar.empty()

        if not all_data.empty:
            st.success(f"✅ Ditemukan total {len(all_data)} perkara dari {len(st.session_state.selected_courts)} lokasi.")
            st.dataframe(all_data, use_container_width=True)
            st.download_button(
                label="📥 Unduh CSV",
                data=all_data.to_csv(index=False),
                file_name="data_perkara_semua_pengadilan.csv",
                mime="text/csv"
            )
        else:
            st.warning("⚠️ Tidak ditemukan data dengan filter yang dimasukkan.")