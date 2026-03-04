document.addEventListener('DOMContentLoaded', function () {
    // --- Element References ---
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');
    const analysisForm = document.getElementById('analysis-form');
    const fileUploadArea = document.getElementById('file-upload-area');
    const fileUpload = document.getElementById('file-upload');
    const fileNameDisplay = document.getElementById('file-name-display');
    
    const yColSelect = document.getElementById('y-col');
    const xColsSelect = document.getElementById('x-cols');
    const analysisTypeSelect = document.getElementById('analysis-type');

    const resultsSection = document.getElementById('results-section');
    const resultsContainer = document.getElementById('results-container');
    const submitButton = document.getElementById('submit-analysis');
    const submitSpinner = document.getElementById('submit-spinner');

    // --- Event Listeners ---
    fileUploadArea.addEventListener('click', () => fileUpload.click());
    fileUpload.addEventListener('change', handleFileSelect);
    analysisForm.addEventListener('submit', handleAnalysisRequest);

    // --- Functions ---

    /**
     * Handles the file selection, updates UI, and fetches column names.
     */
    function handleFileSelect() {
        if (fileUpload.files.length === 0) return;
        
        const file = fileUpload.files[0];
        fileNameDisplay.textContent = `File terpilih: ${file.name}`;
        fetchAndPopulateColumns(file);
    }

    /**
     * Fetches column names from the backend and populates the select dropdowns.
     * @param {File} file The user-selected file.
     */
    async function fetchAndPopulateColumns(file) {
        setColumnSelectsLoading(true);

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('/api/get_columns', {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken },
                body: formData
            });

            const result = await response.json();

            if (!response.ok || result.error) {
                throw new Error(result.error || 'Gagal memuat kolom dari file.');
            }

            populateSelects(result.columns);

        } catch (error) {
            alert(`Error: ${error.message}`);
            resetColumnSelects();
        } finally {
            setColumnSelectsLoading(false);
        }
    }

    /**
     * Populates the Y and X variable select elements with column names.
     * @param {string[]} columns Array of column names.
     */
    function populateSelects(columns) {
        yColSelect.innerHTML = '';
        xColsSelect.innerHTML = '';

        if (columns.length === 0) {
            resetColumnSelects();
            return;
        }

        columns.forEach(col => {
            const option = new Option(col, col);
            yColSelect.add(option.cloneNode(true));
            xColsSelect.add(option.cloneNode(true));
        });

        yColSelect.disabled = false;
        xColsSelect.disabled = false;
    }

    /**
     * Resets the column select dropdowns to their initial state.
     */
    function resetColumnSelects() {
        yColSelect.innerHTML = '<option selected>Unggah file untuk melihat kolom...</option>';
        yColSelect.disabled = true;
        xColsSelect.innerHTML = '';
        xColsSelect.disabled = true;
    }

    /**
     * Sets the loading state for the column select dropdowns.
     * @param {boolean} isLoading Whether to show the loading state.
     */
    function setColumnSelectsLoading(isLoading) {
        if (isLoading) {
            resetColumnSelects();
            yColSelect.firstElementChild.textContent = 'Membaca kolom...';
            yColSelect.disabled = true;
            xColsSelect.disabled = true;
        } 
        // The enabled state is handled by populateSelects
    }

    /**
     * Handles the main analysis form submission.
     * @param {Event} e The form submission event.
     */
    async function handleAnalysisRequest(e) {
        e.preventDefault();

        if (fileUpload.files.length === 0) {
            alert('Harap pilih file data terlebih dahulu.');
            return;
        }

        const selectedXCols = Array.from(xColsSelect.selectedOptions).map(opt => opt.value);
        if (selectedXCols.length === 0) {
            alert('Harap pilih setidaknya satu Variabel Independen (X).');
            return;
        }

        const formData = new FormData();
        formData.append('file', fileUpload.files[0]);
        formData.append('y_col', yColSelect.value);
        formData.append('x_cols', selectedXCols.join(','));
        formData.append('analysis_type', analysisTypeSelect.value);

        setLoadingState(true);
        resultsSection.classList.add('d-none');
        resultsContainer.innerHTML = '';

        try {
            const response = await fetch('/api/run_analysis', {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken },
                body: formData,
            });

            const result = await response.json();

            if (!response.ok || result.error) {
                throw new Error(result.error || 'Terjadi kesalahan saat menjalankan analisis.');
            }
            
            displayAnalysisResults(result);

        } catch (error) {
            showError(error.message);
        } finally {
            setLoadingState(false);
        }
    }

    function setLoadingState(isLoading) {
        submitButton.disabled = isLoading;
        submitSpinner.classList.toggle('d-none', !isLoading);
    }

    function showError(message) {
        resultsContainer.innerHTML = `<div class="alert alert-danger">${message}</div>`;
        resultsSection.classList.remove('d-none');
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }

    function displayAnalysisResults(data) {
        // Hapus ringkasan pembersihan data dari objek utama agar tidak ikut dirender di tempat lain
        const cleaningSummary = data.data_cleaning_summary;
        const encodingMaps = data.encoding_maps;
        delete data.data_cleaning_summary;
        delete data.encoding_maps;

        let summaryHtml = '';
        if (cleaningSummary) {
            summaryHtml += createResultCard('Ringkasan Pembersihan Data', 
                `<p>Untuk memastikan kualitas analisis, baris dengan data tidak valid pada kolom yang dipilih telah dihapus.</p>` +
                createKeyValueList({
                    'Total Baris Asli': cleaningSummary.original_rows,
                    'Baris Setelah Pembersihan': cleaningSummary.cleaned_rows,
                    'Total Baris Dihapus': cleaningSummary.removed_rows
                }) + 
                (cleaningSummary.removed_rows > 0 ? '<div class="alert alert-warning mt-3"><strong>Perhatian:</strong> Sebanyak ' + cleaningSummary.removed_rows + ' baris dihapus karena mengandung nilai kosong atau non-numerik.</div>' : '<div class="alert alert-success mt-3">Semua baris data valid dan digunakan dalam analisis.</div>')
            );
        }

        if (encodingMaps) {
            let encodingContent = '<p>Variabel teks berikut telah dikonversi menjadi angka secara otomatis:</p>';
            for (const [col, mapping] of Object.entries(encodingMaps)) {
                encodingContent += `<h6 class="mt-3">Variabel: ${col}</h6>`;
                const mappingList = Object.entries(mapping).map(([label, code]) => `<li>'${label}' &#8594; ${code}</li>`).join('');
                encodingContent += `<ul>${mappingList}</ul>`;
            }
            summaryHtml += createResultCard('Pengodean Variabel Otomatis', encodingContent);
        }

        // Render hasil utama berdasarkan jenis analisis
        switch (data.analysis_type) {
            case 'binary_logistic':
                renderBinaryResults(data, summaryHtml);
                break;
            case 'multinomial_logistic':
                renderMultinomialResults(data, summaryHtml);
                break;
            case 'ordinal_logistic':
                renderOrdinalResults(data, summaryHtml);
                break;
            default:
                showError('Jenis analisis tidak dikenali.');
        }
        resultsSection.classList.remove('d-none');
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }

    // --- HTML Rendering Helpers (remain unchanged) ---
    const createResultCard = (title, content) => `
        <div class="card shadow-sm mb-4">
            <div class="card-header">${title}</div>
            <div class="card-body">${content}</div>
        </div>`;

    const createTable = (data, headers = null) => {
        if (!data || data.length === 0) return '<p>Tidak ada data untuk ditampilkan.</p>';
        const headerKeys = Object.keys(data[0]);
        const displayHeaders = headers || headerKeys.map(h => h.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()));
        const headerRow = `<thead><tr>${displayHeaders.map(h => `<th>${h}</th>`).join('')}</tr></thead>`;
        const bodyRows = data.map(row => {
            const cells = headerKeys.map(key => {
                let value = row[key];
                if (typeof value === 'number') value = parseFloat(value.toFixed(4));
                return `<td>${value}</td>`;
            }).join('');
            return `<tr>${cells}</tr>`;
        }).join('');
        return `<div class="table-responsive"><table class="table table-striped table-hover">${headerRow}<tbody>${bodyRows}</tbody></table></div>`;
    };

    const createKeyValueList = (data) => {
        let content = '<ul class="list-group list-group-flush">';
        for (const [key, value] of Object.entries(data)) {
            let displayValue = (typeof value === 'number') ? parseFloat(value.toFixed(4)) : value;
            let displayKey = key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
            content += `<li class="list-group-item d-flex justify-content-between align-items-center"><strong>${displayKey}</strong> <span class="badge bg-primary rounded-pill">${displayValue}</span></li>`;
        }
        content += '</ul>';
        return content;
    };

    function renderBinaryResults(data, summaryHtml = '') {
        let html = summaryHtml;

        // --- Model Fit ---
        const fitSummary = {
            'Pseudo R-squared': data.model_fit_summary.pseudo_r_squared,
            'Log-Likelihood': data.model_fit_summary.log_likelihood,
            'AIC': data.model_fit_summary.aic,
            'BIC': data.model_fit_summary.bic,
            'LR Test (p-value)': data.model_fit_summary.lr_test_pvalue
        };
        let modelFitInterpretation = `<div class="alert alert-info mt-3">`;
        if (data.model_fit_summary.is_significant) {
            modelFitInterpretation += `Berdasarkan p-value dari Likelihood-Ratio Test (${data.model_fit_summary.lr_test_pvalue.toFixed(4)}), model ini secara keseluruhan <strong>signifikan secara statistik</strong> dalam memprediksi variabel dependen.`;
        } else {
            modelFitInterpretation += `Berdasarkan p-value dari Likelihood-Ratio Test (${data.model_fit_summary.lr_test_pvalue.toFixed(4)}), model ini secara keseluruhan <strong>tidak signifikan secara statistik</strong>.`;
        }
        modelFitInterpretation += `</div>`;
        html += createResultCard('Kecocokan Model (Model Fit)', createKeyValueList(fitSummary) + modelFitInterpretation);

        // --- Classification Performance ---
        const perfMetrics = {
            'Accuracy': data.classification_performance.accuracy,
            'Precision': data.classification_performance.precision,
            'Recall': data.classification_performance.recall,
            'F1-Score': data.classification_performance.f1_score,
            'AUC': data.classification_performance.auc
        };
        const cm = data.classification_performance.confusion_matrix;
        const cm_table = `
            <p>Kategori Positif: <strong>${data.positive_class_label}</strong></p>
            <table class="table table-bordered text-center">
                <thead><tr><th>Aktual \ Prediksi</th><th>${data.class_mapping['0']} (Neg)</th><th>${data.class_mapping['1']} (Pos)</th></tr></thead>
                <tbody>
                    <tr><th>${data.class_mapping['0']} (Neg)</th><td>${cm.tn} (TN)</td><td>${cm.fp} (FP)</td></tr>
                    <tr><th>${data.class_mapping['1']} (Pos)</th><td>${cm.fn} (FN)</td><td>${cm.tp} (TP)</td></tr>
                </tbody>
            </table>`;
        const perfInterpretation = `
            <div class="alert alert-info mt-3">
                <ul>
                    <li><strong>Akurasi:</strong> Secara keseluruhan, model ini benar dalam memprediksi <strong>${(data.classification_performance.accuracy * 100).toFixed(2)}%</strong> dari semua kasus.</li>
                    <li><strong>Presisi:</strong> Ketika model memprediksi hasilnya adalah '${data.positive_class_label}', prediksinya benar sebesar <strong>${(data.classification_performance.precision * 100).toFixed(2)}%</strong>.</li>
                    <li><strong>Recall (Sensitivitas):</strong> Dari semua kasus yang sebenarnya adalah '${data.positive_class_label}', model ini berhasil mengidentifikasi <strong>${(data.classification_performance.recall * 100).toFixed(2)}%</strong> di antaranya.</li>
                </ul>
            </div>`;
        html += createResultCard('Kinerja Klasifikasi', cm_table + createKeyValueList(perfMetrics) + perfInterpretation);

        // --- Coefficients ---
        html += createResultCard('Koefisien Model (Uji Wald)', createTable(data.coefficients.coeff_table, ['Variabel', 'Koefisien', 'Std. Error', 'z-value', 'P>|z|']));

        // --- Odds Ratio ---
        const oddsTable = createTable(data.coefficients.odds_ratio_table, ['Variabel', 'Odds Ratio', 'P-value', 'CI 2.5%', 'CI 97.5%']);
        let oddsInterpretation = '<div class="alert alert-info mt-3"><h5>Interpretasi Odds Ratio (untuk variabel signifikan P < 0.05):</h5><ul>';
        let significantVars = 0;
        data.coefficients.odds_ratio_table.forEach(row => {
            if (row.Variable !== 'const' && row['p_value'] < 0.05) {
                significantVars++;
                const oddsRatio = row['Odds Ratio'];
                const percentageChange = Math.abs((oddsRatio - 1) * 100).toFixed(2);
                let effect = '';
                if (oddsRatio > 1) {
                    effect = `<strong>meningkatkan</strong> odds untuk '${data.positive_class_label}' sebesar <strong>${percentageChange}%</strong>`;
                } else {
                    effect = `<strong>menurunkan</strong> odds untuk '${data.positive_class_label}' sebesar <strong>${percentageChange}%</strong>`;
                }
                oddsInterpretation += `<li><strong>${row.Variable}:</strong> Setiap kenaikan 1 unit pada variabel ini akan ${effect}, dengan asumsi variabel lain konstan.</li>`;
            }
        });
        if (significantVars === 0) {
            oddsInterpretation += '<li>Tidak ada variabel independen yang ditemukan signifikan secara statistik.</li>';
        }
        oddsInterpretation += '</ul></div>';
        html += createResultCard('Odds Ratio', oddsTable + oddsInterpretation);
        
        // --- Equation ---
        html += createResultCard('Persamaan Model Final', `<p class="formula"><code>${data.regression_model.equation}</code></p>`);

        resultsContainer.innerHTML = html;
    }

    function renderMultinomialResults(data, summaryHtml = '') {
        let html = summaryHtml;

        // --- Model Fit ---
        const fitSummary = {
            'Pseudo R-squared': data.model_fit_summary.pseudo_r_squared,
            'Log-Likelihood': data.model_fit_summary.log_likelihood,
            'LR Test (p-value)': data.model_fit_summary.lr_test_pvalue
        };
        let modelFitInterpretation = `<div class="alert alert-info mt-3">`;
        if (data.model_fit_summary.is_significant) {
            modelFitInterpretation += `Berdasarkan p-value dari Likelihood-Ratio Test (${data.model_fit_summary.lr_test_pvalue.toFixed(4)}), model ini secara keseluruhan <strong>signifikan secara statistik</strong>.`;
        } else {
            modelFitInterpretation += `Berdasarkan p-value dari Likelihood-Ratio Test (${data.model_fit_summary.lr_test_pvalue.toFixed(4)}), model ini secara keseluruhan <strong>tidak signifikan secara statistik</strong>.`;
        }
        modelFitInterpretation += `</div>`;
        html += createResultCard('Kecocokan Model', createKeyValueList(fitSummary) + modelFitInterpretation);

        // --- Classification Performance ---
        const perfMetrics = {
            'Accuracy': data.classification_performance.accuracy,
            'Precision (Macro)': data.classification_performance.precision_macro,
            'Recall (Macro)': data.classification_performance.recall_macro,
            'F1-Score (Macro)': data.classification_performance.f1_macro
        };
        const perfInterpretation = `
            <div class="alert alert-info mt-3">
                <p>Metrik kinerja dihitung menggunakan rata-rata makro, yang berarti setiap kategori diberi bobot yang sama.</p>
                <ul>
                    <li><strong>Akurasi:</strong> Secara keseluruhan, model ini benar dalam memprediksi <strong>${(data.classification_performance.accuracy * 100).toFixed(2)}%</strong> dari semua kasus.</li>
                </ul>
            </div>`;
        html += createResultCard('Kinerja Klasifikasi', createKeyValueList(perfMetrics) + perfInterpretation);

        // --- Odds Ratios by Category ---
        let coeffHtml = `<p>Kategori dasar yang digunakan sebagai perbandingan adalah: <strong>${data.base_category}</strong>.</p>`;
        for (const [category, tables] of Object.entries(data.coefficients_by_category)) {
            const comparisonName = category.replace('_vs_', ' vs ');
            coeffHtml += `<h5 class="mt-4">Perbandingan: ${comparisonName}</h5>`;
            coeffHtml += createTable(tables.odds_ratio_table, ['Variabel', 'Odds Ratio', 'P-value', 'CI 2.5%', 'CI 97.5%']);
            
            let oddsInterpretation = '<div class="alert alert-secondary mt-2"><h6>Interpretasi untuk perbandingan ini (P < 0.05):</h6><ul>';
            let significantVars = 0;
            tables.odds_ratio_table.forEach(row => {
                if (row.Variable !== 'const' && row['p_value'] < 0.05) {
                    significantVars++;
                    const oddsRatio = row['Odds Ratio'];
                    const percentageChange = Math.abs((oddsRatio - 1) * 100).toFixed(2);
                    let effect = '';
                    if (oddsRatio > 1) {
                        effect = `<strong>meningkatkan</strong> odds subjek untuk berada di kategori '${comparisonName.split(' ')[0]}' sebesar <strong>${percentageChange}%</strong>`;
                    } else {
                        effect = `<strong>menurunkan</strong> odds subjek untuk berada di kategori '${comparisonName.split(' ')[0]}' sebesar <strong>${percentageChange}%</strong>`;
                    }
                    oddsInterpretation += `<li><strong>${row.Variable}:</strong> Setiap kenaikan 1 unit akan ${effect}, dibandingkan dengan kategori dasar '${data.base_category}'.</li>`;
                }
            });
            if (significantVars === 0) {
                oddsInterpretation += '<li>Tidak ada variabel signifikan dalam perbandingan ini.</li>';
            }
            oddsInterpretation += '</ul></div>';
            coeffHtml += oddsInterpretation;
        }
        html += createResultCard('Odds Ratio per Kategori', coeffHtml);

        // --- Equations ---
        let eqHtml = data.regression_model.equations.map(eq => `<p class="formula"><code>${eq}</code></p>`).join('');
        html += createResultCard('Persamaan Model Final', eqHtml);

        resultsContainer.innerHTML = html;
    }

    function renderOrdinalResults(data, summaryHtml = '') {
        let html = summaryHtml;

        // --- Model Fit ---
        const fitSummary = {
            'Pseudo R-squared': data.model_fit_summary.pseudo_r_squared,
            'Log-Likelihood': data.model_fit_summary.log_likelihood,
            'LR Test (p-value)': data.model_fit_summary.lr_test_pvalue
        };
        let modelFitInterpretation = `<div class="alert alert-info mt-3">`;
        if (data.model_fit_summary.is_significant) {
            modelFitInterpretation += `Berdasarkan p-value dari Likelihood-Ratio Test (${data.model_fit_summary.lr_test_pvalue.toFixed(4)}), model ini secara keseluruhan <strong>signifikan secara statistik</strong>.`;
        } else {
            modelFitInterpretation += `Berdasarkan p-value dari Likelihood-Ratio Test (${data.model_fit_summary.lr_test_pvalue.toFixed(4)}), model ini secara keseluruhan <strong>tidak signifikan secara statistik</strong>.`;
        }
        modelFitInterpretation += `</div>`;
        html += createResultCard('Kecocokan Model', createKeyValueList(fitSummary) + modelFitInterpretation);

        // --- Classification Performance ---
        const perfMetrics = {
            'Accuracy': data.classification_performance.accuracy,
            'Precision (Macro)': data.classification_performance.precision_macro,
            'Recall (Macro)': data.classification_performance.recall_macro,
            'F1-Score (Macro)': data.classification_performance.f1_macro
        };
        const perfInterpretation = `
            <div class="alert alert-info mt-3">
                <p>Metrik kinerja dihitung menggunakan rata-rata makro, yang berarti setiap kategori diberi bobot yang sama.</p>
                <ul>
                    <li><strong>Akurasi:</strong> Secara keseluruhan, model ini benar dalam memprediksi <strong>${(data.classification_performance.accuracy * 100).toFixed(2)}%</strong> dari semua kasus.</li>
                </ul>
            </div>`;
        html += createResultCard('Kinerja Klasifikasi', createKeyValueList(perfMetrics) + perfInterpretation);

        // --- Odds Ratios (Proportional Odds) ---
        const oddsTable = createTable(data.coefficients.odds_ratio_table, ['Variabel', 'Odds Ratio', 'P-value', 'CI 2.5%', 'CI 97.5%']);
        let oddsInterpretation = '<div class="alert alert-info mt-3"><h5>Interpretasi Odds Ratio (untuk variabel signifikan P < 0.05):</h5><p>Asumsi <i>proportional odds</i> berlaku: pengaruh setiap variabel adalah sama di semua tingkat kategori.</p><ul>';
        let significantVars = 0;
        data.coefficients.odds_ratio_table.forEach(row => {
            if (row.Variable !== 'const' && row['p_value'] < 0.05) {
                significantVars++;
                const oddsRatio = row['Odds Ratio'];
                const percentageChange = Math.abs((oddsRatio - 1) * 100).toFixed(2);
                let effect = '';
                if (oddsRatio > 1) {
                    effect = `<strong>meningkatkan</strong> odds subjek untuk berada di kategori yang lebih tinggi sebesar <strong>${percentageChange}%</strong>`;
                } else {
                    effect = `<strong>menurunkan</strong> odds subjek untuk berada di kategori yang lebih tinggi sebesar <strong>${percentageChange}%</strong>`;
                }
                oddsInterpretation += `<li><strong>${row.Variable}:</strong> Setiap kenaikan 1 unit pada variabel ini akan ${effect}.</li>`;
            }
        });
        if (significantVars === 0) {
            oddsInterpretation += '<li>Tidak ada variabel independen yang ditemukan signifikan secara statistik.</li>';
        }
        oddsInterpretation += '</ul></div>';
        html += createResultCard('Odds Ratio (Proportional Odds)', oddsTable + oddsInterpretation);

        // --- Thresholds ---
        html += createResultCard('Thresholds (Titik Potong)', createTable(data.coefficients.threshold_table));

        resultsContainer.innerHTML = html;
    }
});
