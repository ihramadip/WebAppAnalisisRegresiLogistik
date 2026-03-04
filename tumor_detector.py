import os
import numpy as np
import tensorflow as tf
import requests

# =====================================================================================
# Konfigurasi Model
# =====================================================================================

# GANTI DENGAN URL UNDUHAN LANGSUNG DARI GOOGLE DRIVE
# Ini adalah placeholder, Anda perlu menggantinya dengan link yang benar.
MODEL_URL = 'https://github.com/hasibullah-aman/Brain-Tumor-Classification-DataSet/blob/main/brain_tumor_classification.h5?raw=true' # Contoh link langsung dari GitHub

# Path untuk menyimpan model secara lokal di dalam folder instance
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'instance', 'model')
MODEL_PATH = os.path.join(MODEL_DIR, 'brain_tumor_model.h5')

# Pastikan direktori model ada
os.makedirs(MODEL_DIR, exist_ok=True)

# Spesifikasi yang diasumsikan untuk model
IMAGE_SIZE = (150, 150)
CLASS_LABELS = ['glioma_tumor', 'meningioma_tumor', 'no_tumor', 'pituitary_tumor']

# =====================================================================================
# Fungsi Helper
# =====================================================================================

def download_model(url, destination):
    """Mengunduh file model dari URL jika belum ada secara lokal."""
    if os.path.exists(destination):
        print(f"Model sudah ada di: {destination}")
        return

    print(f"Mengunduh model dari {url}...")
    try:
        response = requests.get(url, stream=True)
        response.raise_for_status() # Memastikan unduhan berhasil
        
        with open(destination, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"Model berhasil diunduh dan disimpan di: {destination}")
    except requests.exceptions.RequestException as e:
        print(f"Gagal mengunduh model: {e}")
        # Jika file korup terbuat, hapus
        if os.path.exists(destination):
            os.remove(destination)
        raise

def preprocess_image(image_path):
    """
    Memuat dan memproses gambar untuk input model.
    1. Memuat gambar dari path.
    2. Mengubah ukuran ke IMAGE_SIZE.
    3. Mengonversi ke array numpy.
    4. Melakukan normalisasi nilai piksel (membagi dengan 255).
    5. Menambahkan dimensi batch.
    """
    img = tf.keras.utils.load_img(image_path, target_size=IMAGE_SIZE)
    img_array = tf.keras.utils.img_to_array(img)
    img_array = img_array / 255.0  # Normalisasi
    img_batch = np.expand_dims(img_array, axis=0) # Menambah dimensi batch
    return img_batch

# =====================================================================================
# Fungsi Prediksi Utama
# =====================================================================================

def predict_tumor(image_path):
    """
    Fungsi utama untuk melakukan prediksi tumor otak dari sebuah gambar.
    """
    try:
        # Langkah 1: Unduh model jika belum ada
        download_model(MODEL_URL, MODEL_PATH)

        # Langkah 2: Muat model Keras
        # Pastikan file model tidak korup dan ada
        if not os.path.exists(MODEL_PATH) or os.path.getsize(MODEL_PATH) == 0:
             raise FileNotFoundError("File model tidak ditemukan atau kosong. Proses unduhan mungkin gagal.")
        
        model = tf.keras.models.load_model(MODEL_PATH)

        # Langkah 3: Pra-pemrosesan gambar
        processed_image = preprocess_image(image_path)

        # Langkah 4: Lakukan prediksi
        prediction_scores = model.predict(processed_image)
        
        # Langkah 5: Terjemahkan hasil prediksi
        predicted_index = np.argmax(prediction_scores, axis=1)[0]
        predicted_class = CLASS_LABELS[predicted_index]
        confidence = float(prediction_scores[0][predicted_index])

        print(f"Prediksi: Kelas = {predicted_class}, Kepercayaan = {confidence:.2f}")

        return {
            "prediction": predicted_class.replace('_', ' ').title(),
            "confidence": confidence,
            "model_used": "Pre-trained CNN"
        }

    except Exception as e:
        print(f"Terjadi kesalahan saat prediksi: {e}")
        # Mengembalikan pesan error yang akan ditampilkan di frontend
        return {
            'error': True,
            'message': str(e)
        }