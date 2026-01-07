import csv
import os
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit

# 1. Die mathematische Form der Wurzelfunktion definieren
# f(x) = a * sqrt(x) + c
def root_func(x, a, c):
    return a * np.sqrt(x) + c

def plot_with_root_regression(filename="highscores.csv"):
    ids = []
    scores = []
    
    if not os.path.exists(filename):
        print("Datei nicht gefunden!")
        return

    with open(filename, mode='r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        for row in reader:
            ids.append(int(row["ID"]))
            scores.append(float(row["Score"]))

    if len(ids) < 2:
        print("Zu wenig Daten.")
        return

    x_data = np.array(ids)
    y_data = np.array(scores)

    # 2. Regression berechnen
    # p0 sind Startwerte für die Suche nach den Parametern a und c
    try:
        popt, _ = curve_fit(root_func, x_data, y_data, p0=[1, 0])
    except Exception as e:
        print(f"Regression fehlgeschlagen: {e}")
        return

    # 3. Plotten
    plt.figure(figsize=(10, 6))
    
    # Echte Daten
    plt.scatter(x_data, y_data, color='blue', alpha=0.4, label='Scores pro Episode', s=15)
    
    # Regressionskurve zeichnen
    x_range = np.linspace(x_data.min(), x_data.max(), 100)
    y_fit = root_func(x_range, *popt)
    plt.plot(x_range, y_fit, color='red', linewidth=3, label=f'Wurzel-Trend: {popt[0]:.2f}*√x + {popt[1]:.2f}')

    # Design
    plt.title('Lernkurve mit Wurzel-Regression', fontsize=14)
    plt.xlabel('Episode (ID)')
    plt.ylabel('Highscore')
    plt.grid(True, which='both', linestyle='--', alpha=0.5)
    plt.legend()
    
    # Optional: Y-Achse bei 0 starten lassen
    plt.ylim(bottom=0)
    
    plt.show()

# Ausführen
plot_with_root_regression()