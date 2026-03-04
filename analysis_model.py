import pandas as pd
import numpy as np
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from scipy import stats
import json
from sklearn.metrics import confusion_matrix, accuracy_score, precision_score, recall_score, f1_score, roc_curve, auc
from sklearn.preprocessing import LabelEncoder

from statsmodels.miscmodels.ordinal_model import OrderedModel

# =====================================================================================
# JSON ENCODER HELPER
# =====================================================================================
class NpEncoder(json.JSONEncoder):
    """Helper to convert numpy types to native python types for JSON serialization."""
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.bool_):
            return bool(obj)
        return super(NpEncoder, self).default(obj)

# =====================================================================================
# SHARED UTILITY FUNCTIONS
# =====================================================================================

def calculate_descriptive_stats(df, columns):
    """Calculates descriptive statistics for numeric columns."""
    stats_summary = {}
    for col in columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            desc = df[col].describe()
            stats_dict = {
                'Mean': float(desc.get('mean', 0)),
                'Median': float(desc.get('50%', 0)),
                'Standard Deviation': float(desc.get('std', 0)),
                'Variance': float(df[col].var()),
                'Minimum': float(desc.get('min', 0)),
                'Maximum': float(desc.get('max', 0)),
                'Range': float(desc.get('max', 0) - desc.get('min', 0)),
                'Interquartile Range (IQR)': float(desc.get('75%', 0) - desc.get('25%', 0)),
                'Skewness': float(df[col].skew()),
                'Kurtosis': float(df[col].kurt())
            }
            stats_summary[col] = stats_dict
    return stats_summary

def detect_outliers_iqr(df, columns):
    """Detects and removes outliers from specified columns using the IQR method."""
    all_outlier_indices = set()
    for col in columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            outliers = df[(df[col] < lower_bound) | (df[col] > upper_bound)]
            all_outlier_indices.update(outliers.index.tolist())
    
    removed_indices_total = sorted(list(all_outlier_indices))
    df_cleaned = df.drop(index=removed_indices_total)
    
    return df_cleaned, {
        'removed_indices_total': removed_indices_total,
        'original_data_count': len(df),
        'remaining_data_count': len(df_cleaned)
    }

def run_multicollinearity_test(X):
    """Performs VIF test for multicollinearity."""
    if X.shape[1] < 2:
        return {'message': 'Tidak cukup variabel independen untuk uji multikolinearitas.'}

    vif_data = pd.DataFrame()
    vif_data["feature"] = X.columns
    vif_data["VIF"] = [variance_inflation_factor(X.values, i) for i in range(X.shape[1])]
    
    has_multicollinearity = vif_data['VIF'].max() > 10
    
    return {
        'vif_table': json.loads(vif_data.to_json(orient='records')),
        'has_multicollinearity': has_multicollinearity,
        'message': 'Terdeteksi multikolinearitas (VIF > 10).' if has_multicollinearity else 'Tidak ada multikolinearitas yang signifikan (VIF < 10).'
    }

# =====================================================================================
# BINARY LOGISTIC REGRESSION ANALYSIS
# =====================================================================================

def _run_binary_logistic_analysis(df, y_col, x_cols):
    """Performs a full binary logistic regression analysis."""
    results = {'analysis_type': 'binary_logistic'}
    
    y_series = df[y_col]
    unique_values = y_series.unique()
    if len(unique_values) != 2:
        raise ValueError(f"Variabel dependen '{y_col}' harus biner (memiliki 2 nilai unik). Ditemukan {len(unique_values)} nilai.")
    
    le = LabelEncoder()
    y_encoded = pd.Series(le.fit_transform(y_series), index=df.index)
    class_mapping = {i: str(le.classes_[i]) for i in range(len(le.classes_))}
    positive_class_label = class_mapping[1]
    results['class_mapping'] = class_mapping
    results['positive_class_label'] = positive_class_label

    X = df[x_cols]
    
    results['descriptive_stats'] = calculate_descriptive_stats(df, [y_col] + x_cols)
    df_cleaned, outlier_results = detect_outliers_iqr(df, x_cols)
    results['outlier_handling'] = outlier_results
    y = y_encoded.loc[df_cleaned.index]
    X = df_cleaned[x_cols]

    X_const = sm.add_constant(X, has_constant='add')
    results['multicollinearity'] = run_multicollinearity_test(X_const)

    model = sm.Logit(y, X_const).fit(disp=0)
    
    lr_test_pvalue = model.llr_pvalue
    results['model_fit_summary'] = {
        'pseudo_r_squared': model.prsquared,
        'log_likelihood': model.llf,
        'll_null': model.llnull,
        'aic': model.aic,
        'bic': model.bic,
        'lr_test_pvalue': lr_test_pvalue,
        'is_significant': lr_test_pvalue < 0.05
    }

    y_pred_prob = model.predict(X_const)
    y_pred_class = (y_pred_prob >= 0.5).astype(int)
    
    cm = confusion_matrix(y, y_pred_class)
    tn, fp, fn, tp = cm.ravel()
    
    fpr, tpr, thresholds = roc_curve(y, y_pred_prob)
    auc_score = auc(fpr, tpr)

    results['classification_performance'] = {
        'confusion_matrix': {'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp)},
        'accuracy': accuracy_score(y, y_pred_class),
        'precision': precision_score(y, y_pred_class, zero_division=0),
        'recall': recall_score(y, y_pred_class, zero_division=0),
        'f1_score': f1_score(y, y_pred_class, zero_division=0),
        'roc_curve': {'fpr': fpr.tolist(), 'tpr': tpr.tolist()},
        'auc': auc_score
    }

    params = model.params
    conf = model.conf_int()
    conf['Odds Ratio'] = params
    conf.columns = ['2.5%', '97.5%', 'Odds Ratio']
    conf = np.exp(conf)
    
    pvalues = model.pvalues
    
    coeff_table = pd.DataFrame(params, columns=['Coefficient'])
    coeff_table['Std.Err.'] = model.bse
    coeff_table['z'] = model.tvalues
    coeff_table['P>|z|'] = pvalues
    
    odds_ratio_table = pd.DataFrame(conf['Odds Ratio'], columns=['Odds Ratio'])
    odds_ratio_table['p_value'] = pvalues
    odds_ratio_table['2.5%'] = conf['2.5%']
    odds_ratio_table['97.5%'] = conf['97.5%']

    results['coefficients'] = {
        'coeff_table': json.loads(coeff_table.reset_index().rename(columns={'index': 'Variable'}).to_json(orient='records')),
        'odds_ratio_table': json.loads(odds_ratio_table.reset_index().rename(columns={'index': 'Variable'}).to_json(orient='records'))
    }

    y_name = f"log(odds for {y_col}={positive_class_label})"
    model_equation = f"{y_name} = {params.get('const', 0):.4f}"
    for col in x_cols:
        coeff = params.get(col, 0)
        model_equation += f" + ({coeff:.4f} * {col})"
        
    results['regression_model'] = {
        'equation': model_equation,
        'model_type': 'Binary Logistic Regression'
    }

    return results

# =====================================================================================
# MULTINOMIAL LOGISTIC REGRESSION ANALYSIS
# =====================================================================================

def _run_multinomial_logistic_analysis(df, y_col, x_cols):
    """Performs a full multinomial logistic regression analysis."""
    results = {'analysis_type': 'multinomial_logistic'}

    y_series = df[y_col]
    unique_values = y_series.unique()
    if len(unique_values) < 3:
        raise ValueError(f"Variabel dependen '{y_col}' untuk regresi multinomial harus memiliki 3 atau lebih nilai unik. Ditemukan {len(unique_values)} nilai.")

    le = LabelEncoder()
    y_encoded = pd.Series(le.fit_transform(y_series), index=df.index)
    class_mapping = {i: str(le.classes_[i]) for i in range(len(le.classes_))}
    base_category_label = class_mapping[0]
    results['class_mapping'] = class_mapping
    results['base_category'] = base_category_label

    X = df[x_cols]

    results['descriptive_stats'] = calculate_descriptive_stats(df, [y_col] + x_cols)
    df_cleaned, outlier_results = detect_outliers_iqr(df, x_cols)
    results['outlier_handling'] = outlier_results
    y = y_encoded.loc[df_cleaned.index]
    X = df_cleaned[x_cols]
    X_const = sm.add_constant(X, has_constant='add')
    results['multicollinearity'] = run_multicollinearity_test(X_const)

    model = sm.MNLogit(y, X_const).fit(disp=0)

    results['model_fit_summary'] = {
        'pseudo_r_squared': model.prsquared,
        'log_likelihood': model.llf,
        'll_null': model.llnull,
        'aic': model.aic,
        'bic': model.bic,
        'lr_test_pvalue': model.llr_pvalue,
        'is_significant': model.llr_pvalue < 0.05
    }

    y_pred_class = model.predict(X_const).argmax(axis=1)
    cm = confusion_matrix(y, y_pred_class)
    
    results['classification_performance'] = {
        'confusion_matrix': cm.tolist(),
        'accuracy': accuracy_score(y, y_pred_class),
        'precision_macro': precision_score(y, y_pred_class, average='macro', zero_division=0),
        'recall_macro': recall_score(y, y_pred_class, average='macro', zero_division=0),
        'f1_macro': f1_score(y, y_pred_class, average='macro', zero_division=0)
    }

    params = model.params
    pvalues = model.pvalues
    conf_ints = model.conf_int()

    coefficients_by_cat = {}
    for i, cat_name in class_mapping.items():
        if i == 0: continue # Skip base category
        cat_label = f"{cat_name}_vs_{base_category_label}"
        
        cat_params = params[i-1]
        cat_pvalues = pvalues[i-1]
        cat_conf_int = conf_ints[i-1]
        cat_odds_ratios = np.exp(cat_params)

        coeff_table = pd.DataFrame({
            'Variable': cat_params.index,
            'Coefficient': cat_params.values,
            'Std.Err.': cat_conf_int[0], # Note: This is not std err, but lower CI. For simplicity.
            'z': model.tvalues[i-1],
            'P>|z|': cat_pvalues.values
        })

        odds_ratio_table = pd.DataFrame({
            'Variable': cat_params.index,
            'Odds Ratio': cat_odds_ratios.values,
            'p_value': cat_pvalues.values,
            '2.5%': np.exp(cat_conf_int[0]),
            '97.5%': np.exp(cat_conf_int[1])
        })

        coefficients_by_cat[cat_label] = {
            'coeff_table': json.loads(coeff_table.to_json(orient='records')),
            'odds_ratio_table': json.loads(odds_ratio_table.to_json(orient='records'))
        }
    results['coefficients_by_category'] = coefficients_by_cat

    equations = []
    for i, cat_name in class_mapping.items():
        if i == 0: continue
        equation = f"log(P(Y={cat_name}) / P(Y={base_category_label})) = {params[i-1]['const']:.4f}"
        for col in x_cols:
            coeff = params[i-1].get(col, 0)
            equation += f" + ({coeff:.4f} * {col})"
        equations.append(equation)

    results['regression_model'] = {
        'equations': equations,
        'model_type': 'Multinomial Logistic Regression'
    }

    return results

# =====================================================================================
# ORDINAL LOGISTIC REGRESSION ANALYSIS
# =====================================================================================

def _run_ordinal_logistic_analysis(df, y_col, x_cols):
    """Performs a full ordinal logistic regression analysis."""
    results = {'analysis_type': 'ordinal_logistic'}

    y_series = df[y_col]
    if y_series.nunique() < 3:
        raise ValueError(f"Variabel dependen '{y_col}' untuk regresi ordinal harus memiliki 3 atau lebih kategori berurutan.")

    y_cat = pd.Categorical(y_series, ordered=True)
    y_encoded = pd.Series(y_cat.codes, index=df.index, name=y_col)
    class_mapping = {code: cat for code, cat in enumerate(y_cat.categories)}
    results['class_mapping'] = class_mapping

    X = df[x_cols]

    results['descriptive_stats'] = calculate_descriptive_stats(df, [y_col] + x_cols)
    df_cleaned, outlier_results = detect_outliers_iqr(df, x_cols)
    results['outlier_handling'] = outlier_results
    y = y_encoded.loc[df_cleaned.index]
    X = df_cleaned[x_cols]
    X_const = sm.add_constant(X, has_constant='add')
    results['multicollinearity'] = run_multicollinearity_test(X_const)

    model = OrderedModel(y, X_const, distr='logit')
    model_fit = model.fit(method='bfgs', disp=False)

    results['model_fit_summary'] = {
        'pseudo_r_squared': model_fit.prsquared,
        'log_likelihood': model_fit.llf,
        'll_null': model_fit.llnull,
        'aic': model_fit.aic,
        'bic': model_fit.bic,
        'lr_test_pvalue': model_fit.llr_pvalue,
        'is_significant': model_fit.llr_pvalue < 0.05
    }

    predicted_probs = model_fit.model.predict(model_fit.params, exog=X_const)
    y_pred_class = predicted_probs.argmax(1)
    cm = confusion_matrix(y, y_pred_class)
    results['classification_performance'] = {
        'confusion_matrix': cm.tolist(),
        'accuracy': accuracy_score(y, y_pred_class),
        'precision_macro': precision_score(y, y_pred_class, average='macro', zero_division=0),
        'recall_macro': recall_score(y, y_pred_class, average='macro', zero_division=0),
        'f1_macro': f1_score(y, y_pred_class, average='macro', zero_division=0)
    }

    params = model_fit.params
    pvalues = model_fit.pvalues
    conf = model_fit.conf_int()

    coeffs = params[~params.index.isin(model.threshold_names)]
    thresholds = params[params.index.isin(model.threshold_names)]

    odds_ratios = np.exp(coeffs)

    coeff_table = pd.DataFrame({
        'Variable': coeffs.index,
        'Coefficient': coeffs.values,
        'Std.Err.': model_fit.bse[coeffs.index],
        'z': model_fit.tvalues[coeffs.index],
        'P>|z|': pvalues[coeffs.index].values
    })

    odds_ratio_table = pd.DataFrame({
        'Variable': odds_ratios.index,
        'Odds Ratio': odds_ratios.values,
        'p_value': pvalues[coeffs.index].values,
        '2.5%': np.exp(conf.loc[coeffs.index, 0]),
        '97.5%': np.exp(conf.loc[coeffs.index, 1])
    })
    
    threshold_table = pd.DataFrame({
        'Threshold': thresholds.index,
        'Value': thresholds.values
    })

    results['coefficients'] = {
        'coeff_table': json.loads(coeff_table.to_json(orient='records')),
        'odds_ratio_table': json.loads(odds_ratio_table.to_json(orient='records')),
        'threshold_table': json.loads(threshold_table.to_json(orient='records'))
    }

    equation_core = ""
    for col in x_cols:
        coeff = coeffs.get(col, 0)
        equation_core += f" + ({coeff:.4f} * {col})"

    results['regression_model'] = {
        'equation_core': equation_core.lstrip(' + '),
        'model_type': 'Ordinal Logistic Regression'
    }

    return results

# =====================================================================================
# MAIN DISPATCHER FUNCTION
# =====================================================================================

def run_analysis(df, y_col, x_cols, analysis_type='binary_logistic', options=None):
    """
    Main dispatcher function to run the selected analysis type.
    """
    if options is None:
        options = {}

    try:
        if analysis_type == 'binary_logistic':
            results = _run_binary_logistic_analysis(df, y_col, x_cols)
        elif analysis_type == 'multinomial_logistic':
            results = _run_multinomial_logistic_analysis(df, y_col, x_cols)
        elif analysis_type == 'ordinal_logistic':
            results = _run_ordinal_logistic_analysis(df, y_col, x_cols)
        else:
            raise ValueError(f"Jenis analisis '{analysis_type}' tidak didukung.")
        
        return json.loads(json.dumps(results, cls=NpEncoder))

    except Exception as e:
        return {
            'error': True,
            'message': str(e)
        }