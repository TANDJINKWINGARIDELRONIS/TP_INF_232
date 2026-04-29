from flask import Flask, render_template, url_for, request, flash, redirect, jsonify
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'database.db')
secret_key = "healthwatch_secret_2024"
app = Flask(__name__)
app.secret_key = secret_key

# ─── Database ──────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users_data (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            age      INTEGER NOT NULL,
            activity REAL    NOT NULL,
            sleep    REAL    NOT NULL,
            gender   TEXT    NOT NULL,
            stress   INTEGER NOT NULL,
            weight   REAL    NOT NULL,
            height   REAL    NOT NULL,
            bmi      REAL    NOT NULL
        )
    ''')
    conn.commit()
    conn.close()


# ─── Helper functions ──────────────────────────────────────────────────────────

def calculate_bmi(weight: float, height: float) -> float:
    """IMC = poids / taille²"""
    if height <= 0:
        return 0.0
    return round(weight / (height ** 2), 2)


def simulate_heart_rate(age: int, activity: float, stress: int, gender: str) -> float:
    """
    Simule un rythme cardiaque au repos (bpm).
    Formule : HR = 70 - 0.12*activity + 1.5*stress - 0.15*age + gender_offset
    """
    gender_offset = 3 if gender == 'F' else 0
    hr = 70 - 0.12 * activity + 1.5 * stress - 0.15 * age + gender_offset
    return round(max(45, min(120, hr)), 1)


def linear_regression(x_vals: list, y_vals: list):
    """
    Régression linéaire simple : y = a*x + b
    Retourne (a, b) calculés sans librairie externe.
    """
    n = len(x_vals)
    if n < 2:
        return 0.0, 0.0
    sum_x = sum(x_vals)
    sum_y = sum(y_vals)
    sum_xy = sum(x * y for x, y in zip(x_vals, y_vals))
    sum_x2 = sum(x ** 2 for x in x_vals)
    denom = n * sum_x2 - sum_x ** 2
    if denom == 0:
        return 0.0, round(sum_y / n, 4)
    a = (n * sum_xy - sum_x * sum_y) / denom
    b = (sum_y - a * sum_x) / n
    return round(a, 4), round(b, 4)


def predict_heart_rate(activity: float, a: float, b: float) -> float:
    return round(a * activity + b, 1)


def validate_form(data: dict) -> list:
    errors = []
    try:
        age = int(data.get('age', 0))
        if not (1 <= age <= 120):
            errors.append('Âge invalide (1–120).')
    except (ValueError, TypeError):
        errors.append('Âge doit être un entier.')
    try:
        activity = float(data.get('activity', -1))
        if not (0 <= activity <= 1440):
            errors.append('Activité invalide (0–1440 min).')
    except (ValueError, TypeError):
        errors.append('Activité doit être un nombre.')
    try:
        sleep = float(data.get('sleep', -1))
        if not (0 <= sleep <= 24):
            errors.append('Sommeil invalide (0–24 h).')
    except (ValueError, TypeError):
        errors.append('Sommeil doit être un nombre.')
    try:
        stress = int(data.get('stress', 0))
        if not (1 <= stress <= 10):
            errors.append('Stress invalide (1–10).')
    except (ValueError, TypeError):
        errors.append('Stress doit être un entier.')
    try:
        weight = float(data.get('weight', 0))
        if not (20 <= weight <= 300):
            errors.append('Poids invalide (20–300 kg).')
    except (ValueError, TypeError):
        errors.append('Poids doit être un nombre.')
    try:
        height = float(data.get('height', 0))
        if not (0.5 <= height <= 2.5):
            errors.append('Taille invalide (0.5–2.5 m).')
    except (ValueError, TypeError):
        errors.append('Taille doit être un nombre.')
    if data.get('gender') not in ('M', 'F', 'Other'):
        errors.append('Genre invalide.')
    return errors


def bmi_category(bmi: float) -> str:
    if bmi < 18.5:
        return 'Sous-poids'
    if bmi < 25:
        return 'Normal'
    if bmi < 30:
        return 'Surpoids'
    return 'Obésité'


def correlation_coefficient(x, y):
    """Calcule le coefficient de corrélation de Pearson"""
    n = len(x)
    if n < 2:
        return 0
    
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    
    cov = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(n))
    std_x = (sum((xi - mean_x) ** 2 for xi in x)) ** 0.5
    std_y = (sum((yi - mean_y) ** 2 for yi in y)) ** 0.5
    
    if std_x == 0 or std_y == 0:
        return 0
    
    return cov / (std_x * std_y)


# ─── Routes principales ───────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/analyse')
def analyse():
    return render_template('analyse.html')


@app.route('/formulaire', methods=['GET', 'POST'])
def formulaire():
    if request.method == 'POST':
        data = request.form.to_dict()
        errors = validate_form(data)
        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('formulaire.html', form_data=data)

        age = int(data['age'])
        activity = float(data['activity'])
        sleep = float(data['sleep'])
        gender = data['gender']
        stress = int(data['stress'])
        weight = float(data['weight'])
        height = float(data['height'])
        bmi = calculate_bmi(weight, height)

        conn = get_db()
        conn.execute(
            'INSERT INTO users_data (age, activity, sleep, gender, stress, weight, height, bmi) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (age, activity, sleep, gender, stress, weight, height, bmi)
        )
        conn.commit()
        conn.close()

        flash('Données enregistrées avec succès !', 'success')
        return redirect(url_for('dashboard'))

    return render_template('formulaire.html', form_data={})


@app.route('/Historiques')
def historiques():
    conn = get_db()
    rows = conn.execute('SELECT * FROM users_data ORDER BY id DESC').fetchall()
    conn.close()

    records = [dict(r) for r in rows]
    for r in records:
        r['heart_rate'] = simulate_heart_rate(r['age'], r['activity'], r['stress'], r['gender'])
        r['bmi_category'] = bmi_category(r['bmi'])

    if records:
        hrs = [r['heart_rate'] for r in records]
        activities = [r['activity'] for r in records]
        bmis = [r['bmi'] for r in records]
        sleeps = [r['sleep'] for r in records]

        stats = {
            'count': len(records),
            'avg_hr': round(sum(hrs) / len(hrs), 1),
            'avg_bmi': round(sum(bmis) / len(bmis), 1),
            'avg_sleep': round(sum(sleeps) / len(sleeps), 1),
            'avg_activity': round(sum(activities) / len(activities), 1),
            'min_hr': min(hrs),
            'max_hr': max(hrs),
        }
    else:
        stats = None

    return render_template('historiques.html', records=records, stats=stats)


@app.route('/dashboard')
def dashboard():
    conn = get_db()
    rows = conn.execute('SELECT * FROM users_data ORDER BY id DESC').fetchall()
    conn.close()

    records = [dict(r) for r in rows]
    for r in records:
        r['heart_rate'] = simulate_heart_rate(r['age'], r['activity'], r['stress'], r['gender'])
        r['bmi_category'] = bmi_category(r['bmi'])

    if records:
        hrs = [r['heart_rate'] for r in records]
        activities = [r['activity'] for r in records]
        bmis = [r['bmi'] for r in records]
        sleeps = [r['sleep'] for r in records]

        stats = {
            'count': len(records),
            'avg_hr': round(sum(hrs) / len(hrs), 1),
            'avg_bmi': round(sum(bmis) / len(bmis), 1),
            'avg_sleep': round(sum(sleeps) / len(sleeps), 1),
            'avg_activity': round(sum(activities) / len(activities), 1),
            'min_hr': min(hrs),
            'max_hr': max(hrs),
        }

        a, b = linear_regression(activities, hrs)
        pred_hr = predict_heart_rate(stats['avg_activity'], a, b)
        regression = {
            'a': a,
            'b': b,
            'prediction': pred_hr,
            'at_activity': stats['avg_activity']
        }
    else:
        stats = {
            'count': 0,
            'avg_hr': 0,
            'avg_bmi': 0,
            'avg_sleep': 0,
            'avg_activity': 0,
            'min_hr': 0,
            'max_hr': 0
        }
        regression = {
            'a': 0,
            'b': 0,
            'prediction': 0,
            'at_activity': 0
        }

    return render_template('dashboard.html', records=records,
                           stats=stats, regression=regression)


# ─── Routes API ───────────────────────────────────────────────────────────────

@app.route('/api/chart-data')
def chart_data():
    """API pour les données des graphiques du dashboard"""
    conn = get_db()
    rows = conn.execute('SELECT * FROM users_data ORDER BY id DESC').fetchall()
    conn.close()

    records = [dict(r) for r in rows]
    for r in records:
        r['heart_rate'] = simulate_heart_rate(r['age'], r['activity'], r['stress'], r['gender'])
        r['bmi_category'] = bmi_category(r['bmi'])

    if not records:
        return jsonify({
            'scatter': [],
            'hist_labels': [],
            'hist_data': [],
            'regression_line': []
        })

    # Données pour scatter plot
    scatter_data = [{'x': r['activity'], 'y': r['heart_rate'], 'bmi': r['bmi']} for r in records]

    # Régression linéaire
    activities = [r['activity'] for r in records]
    hrs = [r['heart_rate'] for r in records]
    a, b = linear_regression(activities, hrs)

    x_min, x_max = min(activities), max(activities)
    regression_line = [
        {'x': x_min, 'y': round(a * x_min + b, 1)},
        {'x': x_max, 'y': round(a * x_max + b, 1)}
    ]

    # Histogramme des fréquences cardiaques
    min_hr = int(min(hrs))
    max_hr = int(max(hrs))
    bins = 6
    
    if max_hr == min_hr:
        # Si toutes les valeurs sont identiques
        hist_labels = [f'{min_hr}-{min_hr}']
        hist_data = [len(hrs)]
    else:
        bin_width = (max_hr - min_hr) / bins
        hist_labels = []
        hist_data = [0] * bins

        for i in range(bins):
            low = int(min_hr + i * bin_width)
            high = int(min_hr + (i + 1) * bin_width)
            hist_labels.append(f'{low}-{high}')

        for hr in hrs:
            bin_index = min(int((hr - min_hr) / bin_width), bins - 1)
            hist_data[bin_index] += 1

    return jsonify({
        'scatter': scatter_data,
        'hist_labels': hist_labels,
        'hist_data': hist_data,
        'regression_line': regression_line
    })


@app.route('/api/historique')
def api_historique():
    """API pour la page historique avec filtrage"""
    conn = get_db()
    rows = conn.execute('SELECT * FROM users_data ORDER BY id DESC').fetchall()
    conn.close()

    records = []
    for r in rows:
        record = dict(r)
        record['bmi_category'] = bmi_category(record['bmi'])
        records.append(record)

    return jsonify(records)


@app.route('/api/delete/<int:record_id>', methods=['DELETE'])
def delete_record(record_id):
    """Supprimer un enregistrement"""
    try:
        conn = get_db()
        conn.execute('DELETE FROM users_data WHERE id = ?', (record_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/analytics')
def analytics_data():
    """Données pour graphiques d'analyse avancée"""
    conn = get_db()
    rows = conn.execute('SELECT * FROM users_data ORDER BY id DESC').fetchall()
    conn.close()

    records = [dict(r) for r in rows]
    for r in records:
        r['heart_rate'] = simulate_heart_rate(r['age'], r['activity'], r['stress'], r['gender'])
        r['bmi_category'] = bmi_category(r['bmi'])

    if not records:
        return jsonify({})

    # Matrice de corrélation simplifiée
    correlations = {
        'age_hr': round(correlation_coefficient([r['age'] for r in records], [r['heart_rate'] for r in records]), 2),
        'activity_hr': round(correlation_coefficient([r['activity'] for r in records], [r['heart_rate'] for r in records]), 2),
        'stress_hr': round(correlation_coefficient([r['stress'] for r in records], [r['heart_rate'] for r in records]), 2),
        'sleep_hr': round(correlation_coefficient([r['sleep'] for r in records], [r['heart_rate'] for r in records]), 2),
        'bmi_hr': round(correlation_coefficient([r['bmi'] for r in records], [r['heart_rate'] for r in records]), 2)
    }

    # Distribution par genre
    genders = {'M': 0, 'F': 0, 'Other': 0}
    for r in records:
        genders[r['gender']] = genders.get(r['gender'], 0) + 1

    # Distribution IMC
    bmi_dist = {'Sous-poids': 0, 'Normal': 0, 'Surpoids': 0, 'Obésité': 0}
    for r in records:
        cat = r['bmi_category']
        bmi_dist[cat] = bmi_dist.get(cat, 0) + 1

    # Évolution temporelle
    timeline = []
    for r in records[:20]:  # 20 derniers
        timeline.append({
            'id': r['id'],
            'hr': r['heart_rate'],
            'bmi': r['bmi'],
            'stress': r['stress']
        })

    return jsonify({
        'correlations': correlations,
        'gender_dist': genders,
        'bmi_dist': bmi_dist,
        'timeline': list(reversed(timeline))
    })


# ─── Démarrage ─────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    init_db()
    app.run(debug=True)