# Web App Analisis Regresi Logistik

Aplikasi web berbasis Flask yang dirancang untuk melakukan berbagai jenis analisis Regresi Logistik pada dataset (CSV/Excel) secara otomatis dan mendalam.

## Fitur Utama

### 1. Analisis Regresi Komprehensif
Aplikasi ini mendukung tiga varian utama regresi logistik:
*   **Binary Logistic Regression:** Digunakan ketika variabel dependen memiliki 2 kategori (biner).
*   **Multinomial Logistic Regression:** Digunakan untuk variabel dependen dengan lebih dari 2 kategori yang tidak berurutan (nominal).
*   **Ordinal Logistic Regression:** Digunakan untuk variabel dependen dengan lebih dari 2 kategori yang memiliki urutan logis (ordinal).

### 2. Pengolahan Data Otomatis
*   **Format File:** Mendukung unggahan file format `.csv`, `.xlsx`, dan `.xls`.
*   **Label Encoding:** Secara otomatis mengonversi variabel kategorikal (string) menjadi angka agar dapat diolah oleh model statistik.
*   **Pembersihan Data:** Menangani nilai kosong (`NaN`) dan mendeteksi serta menghapus pencilan (outliers) menggunakan metode Interquartile Range (IQR).

### 3. Output Statistik Lengkap
*   **Statistik Deskriptif:** Mean, Median, Std Dev, Variance, Skewness, Kurtosis, dll.
*   **Uji Multikolinearitas:** Perhitungan Variance Inflation Factor (VIF) untuk memastikan variabel independen tidak saling berkorelasi kuat.
*   **Model Fit Summary:** Pseudo R-squared, Log-Likelihood, AIC, BIC, dan Likelihood Ratio (LR) Test.
*   **Performa Klasifikasi:** Confusion Matrix (TN, FP, FN, TP), Accuracy, Precision, Recall, dan F1-Score.
*   **Visualisasi:** Kurva ROC dan skor AUC (khusus untuk model biner).

### 4. Manajemen Pengguna & Keamanan
*   **Role-Based Access:** Mendukung peran Admin dan User biasa.
*   **Dashboard Admin:** Panel khusus untuk menambah, mengedit, atau menghapus pengguna.
*   **Sesi Aman:** Pencegahan login ganda (concurrent session) dan perlindungan CSRF.
*   **Rate Limiting:** Pembatasan percobaan login untuk mencegah serangan brute-force.

## Teknologi yang Digunakan

*   **Backend:** Python 3.x, Flask, Flask-SQLAlchemy, Flask-Login, Flask-Bcrypt, Flask-WTF.
*   **Data Science:** Pandas, NumPy, Statsmodels, Scikit-learn, SciPy.
*   **Database:** PostgreSQL (konfigurasi default) atau SQLite.
*   **Frontend:** HTML5, Vanilla CSS, JavaScript (Fetch API).

## Cara Menjalankan Aplikasi

### 1. Prasyarat
*   Python 3.9 atau lebih tinggi.
*   Database PostgreSQL (sesuai konfigurasi di `config.py`).

### 2. Instalasi
1.  Clone repository:
    ```bash
    git clone https://github.com/ihramadip/WebAppAnalisisRegresiLogistik.git
    cd WebAppAnalisisRegresiLogistik
    ```
2.  Buat dan aktifkan virtual environment:
    ```bash
    python -m venv venv
    venv\Scripts\activate  # Windows
    source venv/bin/activate # Linux/Mac
    ```
3.  Instal dependensi:
    ```bash
    pip install -r requirements.txt
    ```

### 3. Konfigurasi
Sesuaikan variabel lingkungan atau file `config.py`:
*   `SECRET_KEY`: Kunci rahasia aplikasi.
*   `DATABASE_URL`: URL koneksi database (misal: `postgresql://user:pass@localhost/db_name`).

### 4. Manajemen Pengguna
Gunakan skrip `manage_users.py` untuk membuat akun admin pertama kali:
```bash
python manage_users.py adduser <username> --admin
```

### 5. Jalankan Aplikasi
```bash
python app.py
```
Aplikasi akan berjalan di `http://127.0.0.1:5000`.

## Lisensi
Aplikasi ini dikembangkan untuk tujuan analisis data dan penelitian. Silakan gunakan dan kembangkan lebih lanjut.

---
*Dikembangkan oleh Ihramadip*
