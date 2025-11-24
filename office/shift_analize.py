import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

# --- 1. KONFIGURASI HALAMAN ---
st.set_page_config(page_title="Dashboard Analisa Outlet", layout="wide", page_icon="📊")

# CSS Kustom
st.markdown("""
    <style>
    .main { background-color: #f4f6f9; }
    h1 { color: #1e3a8a; }
    div[data-testid="stMetricValue"] { font-size: 1.2rem; }
    </style>
    """, unsafe_allow_html=True)

st.title("📊 Dashboard Analisa Operasional")
st.write("Upload laporan CSV MokaPOS untuk analisa otomatis.")
st.markdown("---")

# --- 2. UPLOAD FILE ---
uploaded_file = st.file_uploader("📂 Pilih File CSV Laporan Shift", type=['csv'])

if uploaded_file is not None:
    try:
        # --- AMBIL NAMA FILE SUMBER ---
        nama_file_asli = uploaded_file.name
        nama_outlet = os.path.splitext(nama_file_asli)[0]

        # --- OLAH DATA ---
        df = pd.read_csv(uploaded_file)

        # Cleaning Angka
        def clean_currency(x):
            if isinstance(x, str):
                clean = x.replace(',', '').replace('-', '0').strip()
                return pd.to_numeric(clean, errors='coerce')
            return x

        cols_money = [col for col in df.columns if 'Payment' in col or 'Total' in col or 'Sales' in col]
        for col in cols_money:
            df[col] = df[col].apply(clean_currency).fillna(0)

        # Mapping Kolom
        col_cash = 'Expected Cash Payment'
        col_online = 'Expected Online Delivery Payment'
        cols_non_cash = [c for c in df.columns if ('Expected' in c) and ('Payment' in c) 
                         and (c not in [col_cash, col_online])]
        
        df['Total Tunai'] = df[col_cash] if col_cash in df.columns else 0
        df['Total Online'] = df[col_online] if col_online in df.columns else 0
        df['Total Transfer_QRIS'] = df[cols_non_cash].sum(axis=1)
        
        # Total Real (Omzet Kotor)
        df['Total Omzet'] = df['Total Tunai'] + df['Total Online'] + df['Total Transfer_QRIS']

        # Waktu
        df['Starting Shift'] = pd.to_datetime(df['Starting Shift'], format='%d-%m-%Y %H:%M')
        df['Ending Shift'] = pd.to_datetime(df['Ending Shift'], format='%d-%m-%Y %H:%M', errors='coerce')
        df['Waktu Mulai'] = df['Starting Shift'] + pd.Timedelta(hours=1)
        df['Jam Mulai'] = df['Waktu Mulai'].dt.hour
        
        # Deteksi Periode
        min_date = df['Waktu Mulai'].min()
        max_date = df['Waktu Mulai'].max()
        periode_str = f"{min_date.strftime('%d %b %Y')} - {max_date.strftime('%d %b %Y')}"
        nama_file_download = f"Analisa_{nama_outlet}_{min_date.strftime('%d-%b')}_sd_{max_date.strftime('%d-%b')}.csv"

        # Kategori Shift
        def categorize_shift(hour):
            if 7 <= hour < 15: return 'SHIFT 2 (Pagi-Sore)'
            elif 15 <= hour < 23: return 'SHIFT 3 (Sore-Malam)'
            else: return 'SHIFT 1 (Dini Hari)'

        df['Shift Name'] = df['Jam Mulai'].apply(categorize_shift)

        # --- AGREGASI UTAMA ---
        grp = df.groupby('Shift Name', observed=False)
        avg_shift = pd.DataFrame()
        avg_shift['Jumlah Shift'] = grp['Starting Shift'].count()
        avg_shift['Rata2 Tunai'] = grp['Total Tunai'].mean().fillna(0).astype(int)
        avg_shift['Rata2 Transfer/QRIS'] = grp['Total Transfer_QRIS'].mean().fillna(0).astype(int)
        avg_shift['Rata2 Online Delivery'] = grp['Total Online'].mean().fillna(0).astype(int)
        avg_shift['Rata2 Total'] = (avg_shift['Rata2 Tunai'] + avg_shift['Rata2 Transfer/QRIS'] + avg_shift['Rata2 Online Delivery'])

        # Tambahan Informasi Berguna (Persentase)
        # Menghindari pembagian nol
        avg_shift['% Tunai'] = (avg_shift['Rata2 Tunai'] / avg_shift['Rata2 Total'].replace(0, 1) * 100)
        avg_shift['% Online'] = (avg_shift['Rata2 Online Delivery'] / avg_shift['Rata2 Total'].replace(0, 1) * 100)

        # --- TAMPILAN DASHBOARD ---
        
        st.header(f"Laporan Outlet: {nama_outlet}")
        st.info(f"📅 Periode Laporan: **{periode_str}**")

        # 1. GRAFIK (Visual)
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Grafik Rata-rata Omzet")
            fig1, ax1 = plt.subplots(figsize=(6, 4))
            sns.barplot(data=avg_shift.reset_index(), x='Shift Name', y='Rata2 Total', 
                        hue='Shift Name', palette='viridis', dodge=False, ax=ax1)
            if ax1.get_legend(): ax1.get_legend().remove()
            ax1.set_ylabel("Rp")
            ax1.tick_params(axis='x', rotation=15)
            for container in ax1.containers:
                ax1.bar_label(container, fmt='%d', padding=3, fontsize=9)
            st.pyplot(fig1)

        with col2:
            st.subheader("Grafik Metode Bayar")
            fig2, ax2 = plt.subplots(figsize=(6, 4))
            avg_shift[['Rata2 Tunai', 'Rata2 Transfer/QRIS', 'Rata2 Online Delivery']].plot(
                kind='bar', stacked=True, color=['#2ecc71', '#3498db', '#e74c3c'], width=0.7, ax=ax2
            )
            ax2.legend(fontsize='small', bbox_to_anchor=(1, 1))
            ax2.tick_params(axis='x', rotation=15)
            st.pyplot(fig2)

        st.markdown("---")

        # 2. TABEL DATA (Angka Detail)
        st.subheader("📋 Rincian Data Angka (Rata-rata per Shift)")
        
        # Buat copy untuk tampilan (agar data asli tetap angka)
        tabel_tampil = avg_shift.copy()
        tabel_tampil['% Tunai'] = tabel_tampil['% Tunai'].map('{:.1f}%'.format)
        tabel_tampil['% Online'] = tabel_tampil['% Online'].map('{:.1f}%'.format)
        
        kolom_urut = ['Jumlah Shift', 'Rata2 Total', 'Rata2 Tunai', '% Tunai', 'Rata2 Transfer/QRIS', 'Rata2 Online Delivery', '% Online']
        
        st.dataframe(
            tabel_tampil[kolom_urut].style.format({
                'Rata2 Total': 'Rp {:,.0f}',
                'Rata2 Tunai': 'Rp {:,.0f}',
                'Rata2 Transfer/QRIS': 'Rp {:,.0f}',
                'Rata2 Online Delivery': 'Rp {:,.0f}',
            }),
            use_container_width=True
        )

        # 3. INFORMASI BERGUNA LAINNYA
        st.subheader("🔍 Informasi & Deteksi Masalah")
        
        col_info1, col_info2 = st.columns(2)
        
        with col_info1:
            st.write("**⚠️ Shift 1 Low Performance (< 1 Juta)**")
            low_performers = df[(df['Shift Name'] == 'SHIFT 1 (Dini Hari)') & (df['Total Omzet'] < 1000000)].copy()
            
            if len(low_performers) > 0:
                st.error(f"Terdeteksi **{len(low_performers)} hari** dimana Shift 1 omzetnya drop.")
                with st.expander("Lihat Tanggal & Kasir (Klik Disini)"):
                    tabel_low = low_performers[['Waktu Mulai', 'Name', 'Total Omzet']].copy()
                    tabel_low['Waktu Mulai'] = tabel_low['Waktu Mulai'].dt.strftime('%d %b %Y, %H:%M')
                    st.dataframe(tabel_low.style.format({'Total Omzet': 'Rp {:,.0f}'}), hide_index=True)
            else:
                st.success("Aman. Tidak ada Shift 1 yang omzetnya anjlok drastis.")

        with col_info2:
            st.write("**💵 Dominasi Tunai Berlebih (> 70%)**")
            # PERBAIKAN DI SINI: Langsung cek kolom angka, tidak perlu ubah ke string dulu
            high_cash = avg_shift[avg_shift['% Tunai'] > 70].copy()
            
            if len(high_cash) > 0:
                st.warning(f"Ada **{len(high_cash)} Shift** dengan rasio tunai sangat tinggi.")
                st.write("Saran: Cek apakah kasir aktif menawarkan QRIS/Transfer?")
                # Format tampilan khusus tabel kecil ini
                tabel_high_cash = high_cash[['% Tunai']].copy()
                tabel_high_cash['% Tunai'] = tabel_high_cash['% Tunai'].map('{:.1f}%'.format)
                st.dataframe(tabel_high_cash, use_container_width=True)
            else:
                st.success("Komposisi pembayaran sehat (Tunai & Non-Tunai seimbang).")

        # Tombol Download
        st.markdown("---")
        csv = avg_shift.to_csv().encode('utf-8')
        st.download_button(
            label=f"📥 Download Data CSV ({nama_outlet})",
            data=csv,
            file_name=nama_file_download,
            mime='text/csv',
        )

    except Exception as e:
        st.error(f"Gagal memproses file: {e}")
