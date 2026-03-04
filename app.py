import os
import os
import uuid
import pandas as pd
from functools import wraps
from flask import (Flask, request, jsonify, render_template, redirect, url_for, flash, session)
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from dotenv import load_dotenv

# Muat environment variables dari .env file
load_dotenv()

# Import dari file lokal
from config import Config
from models import db, bcrypt, User
from forms import LoginForm, UserForm, AdminUserEditForm
import analysis_model # <-- Mengganti ke model analisis regresi

# Import keamanan
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Inisialisasi Aplikasi Flask
app = Flask(__name__)
app.config.from_object(Config)

# Konfigurasi folder upload (tidak digunakan lagi untuk file, tapi path instance tetap relevan)
app.config['UPLOAD_FOLDER'] = os.path.join(app.instance_path, 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
app.config['ALLOWED_EXTENSIONS'] = {'csv', 'xlsx', 'xls'} # Izinkan CSV dan Excel

# Inisialisasi ekstensi
db.init_app(app)
bcrypt.init_app(app)
csrf = CSRFProtect(app)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"]
)

# Konfigurasi Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = "Harap login untuk mengakses halaman ini."
login_manager.login_message_category = "info"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Helper & Dekorator ---

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            flash('Anda tidak memiliki izin untuk mengakses halaman ini.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# --- Rute Otentikasi & Sesi (Tidak Berubah) ---

@app.before_request
def check_concurrent_login():
    # Dikecualikan endpoint 'static'
    if current_user.is_authenticated and request.endpoint != 'static':
        if 'current_session_id' in session and current_user.current_session_id != session['current_session_id']:
            logout_user()
            flash('Anda telah login dari lokasi lain. Sesi Anda telah diakhiri.', 'info')
            return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute", error_message="Terlalu banyak percobaan login, coba lagi nanti.")
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            new_session_id = str(uuid.uuid4())
            user.current_session_id = new_session_id
            db.session.add(user)
            db.session.commit()
            session['current_session_id'] = new_session_id
            login_user(user)
            flash('Login berhasil!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Login gagal. Periksa kembali username dan password Anda.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    if current_user.is_authenticated:
        current_user.current_session_id = None
        db.session.add(current_user)
        db.session.commit()
    logout_user()
    flash('Anda telah berhasil logout.', 'success')
    return redirect(url_for('login'))

# --- Rute Aplikasi Utama ---

@app.route('/')
@login_required
def index():
    return render_template('index.html')

# --- RUTE API BARU UNTUK ANALISIS REGRESI ---
@app.route('/api/run_analysis', methods=['POST'])
@login_required
@csrf.exempt # CSRF di-handle via header X-CSRFToken di JS
def run_analysis_api():
    # Validasi input dasar
    if 'file' not in request.files:
        return jsonify({'error': 'Tidak ada file data yang diunggah.'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Nama file kosong.'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': 'Format file tidak valid. Harap unggah file .csv, .xlsx, atau .xls'}), 400

    y_col = request.form.get('y_col')
    x_cols_str = request.form.get('x_cols')
    analysis_type = request.form.get('analysis_type')

    if not all([y_col, x_cols_str, analysis_type]):
        return jsonify({'error': 'Parameter tidak lengkap: Variabel Y, Variabel X, dan Jenis Analisis harus diisi.'}), 400

    try:
        # Membaca file berdasarkan ekstensinya
        file_ext = file.filename.rsplit('.', 1)[1].lower()
        if file_ext in ['xlsx', 'xls']:
            df = pd.read_excel(file)
        else: # Asumsikan CSV
            df = pd.read_csv(file)
        
        # Membersihkan dan memisahkan nama kolom X
        x_cols = [col.strip() for col in x_cols_str.split(',') if col.strip()]

        # Memastikan semua kolom yang diminta ada di DataFrame
        all_cols = [y_col] + x_cols
        missing_cols = [col for col in all_cols if col not in df.columns]
        if missing_cols:
            return jsonify({'error': f"Kolom tidak ditemukan di file: {', '.join(missing_cols)}"}), 400

        # --- LANGKAH PEMBERSIHAN & PENGKODEAN DATA ---
        encoding_maps = {}
        # Iterasi melalui semua kolom yang dipilih untuk analisis
        for col in all_cols:
            # Jika kolom berisi data non-numerik (tipe objek)
            if df[col].dtype == 'object':
                # Gunakan LabelEncoder untuk mengubah string menjadi angka
                from sklearn.preprocessing import LabelEncoder
                le = LabelEncoder()
                df[col] = le.fit_transform(df[col])
                # Simpan pemetaan untuk ditampilkan ke pengguna
                encoding_maps[col] = {label: int(code) for code, label in enumerate(le.classes_)}
            else:
                # Jika kolom sudah numerik, tetap pastikan tidak ada nilai non-numerik yang menyelinap
                df[col] = pd.to_numeric(df[col], errors='coerce')

        # Hapus baris yang memiliki nilai NaN di kolom yang dipilih (setelah pemaksaan numerik)
        original_rows = len(df)
        df.dropna(subset=all_cols, inplace=True)
        cleaned_rows = len(df)

        if cleaned_rows == 0:
            return jsonify({'error': 'Tidak ada data yang valid tersisa setelah pembersihan. Periksa file Anda untuk nilai kosong atau non-numerik di kolom yang dipilih.'}), 400
        # --- AKHIR PEMBERSIHAN & PENGKODEAN ---

        # Menjalankan analisis dari analysis_model.py
        results = analysis_model.run_analysis(df, y_col, x_cols, analysis_type)

        # Tambahkan info pembersihan dan pemetaan ke hasil
        results['data_cleaning_summary'] = {
            'original_rows': original_rows,
            'cleaned_rows': cleaned_rows,
            'removed_rows': original_rows - cleaned_rows
        }
        if encoding_maps:
            results['encoding_maps'] = encoding_maps

        return jsonify(results)

    except Exception as e:
        app.logger.error(f"Error during analysis: {e}")
        return jsonify({'error': f'Terjadi kesalahan saat memproses file: {str(e)}'}), 500

# --- RUTE API UNTUK MENDAPATKAN KOLOM DARI FILE ---
@app.route('/api/get_columns', methods=['POST'])
@login_required
@csrf.exempt
def get_columns_api():
    if 'file' not in request.files:
        return jsonify({'error': 'Tidak ada file yang diunggah.'}), 400
    
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'File tidak valid.'}), 400

    try:
        file_ext = file.filename.rsplit('.', 1)[1].lower()
        if file_ext in ['xlsx', 'xls']:
            df = pd.read_excel(file, nrows=0) # Hanya baca header
        else:
            df = pd.read_csv(file, nrows=0) # Hanya baca header
        
        return jsonify({'columns': df.columns.tolist()})

    except Exception as e:
        app.logger.error(f"Error reading columns: {e}")
        return jsonify({'error': f'Gagal membaca kolom dari file: {str(e)}'}), 500


# --- Rute Panel Admin ---
@app.route('/admin')
@admin_required
def admin_dashboard():
    users = User.query.all()
    return render_template('admin/dashboard.html', users=users)

@app.route('/admin/users')
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin/users.html', users=users)

@app.route('/admin/users/add', methods=['GET', 'POST'])
@admin_required
def admin_add_user():
    form = UserForm()
    if form.validate_on_submit():
        new_user = User(username=form.username.data, is_admin=form.is_admin.data)
        new_user.set_password(form.password.data)
        db.session.add(new_user)
        db.session.commit()
        flash(f'Pengguna {new_user.username} berhasil ditambahkan!', 'success')
        return redirect(url_for('admin_users'))
    return render_template('admin/add_user.html', form=form)

@app.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)
    form = AdminUserEditForm(original_username=user.username)
    if form.validate_on_submit():
        user.username = form.username.data
        user.is_admin = form.is_admin.data
        if form.password.data:
            user.set_password(form.password.data)
        db.session.commit()
        flash(f'Pengguna {user.username} berhasil diperbarui!', 'success')
        return redirect(url_for('admin_users'))
    elif request.method == 'GET':
        form.username.data = user.username
        form.is_admin.data = user.is_admin
    return render_template('admin/edit_user.html', form=form, user=user)

@app.route('/admin/users/delete/<int:user_id>', methods=['POST'])
@admin_required
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('Anda tidak bisa menghapus akun Anda sendiri!', 'danger')
        return redirect(url_for('admin_users'))
    db.session.delete(user)
    db.session.commit()
    flash(f'Pengguna {user.username} berhasil dihapus!', 'success')
    return redirect(url_for('admin_users'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
