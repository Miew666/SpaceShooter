import os

# Name der Ausgabedatei
OUTPUT_FILE = "projekt_kontext.txt"

# Ordner, die die KI NICHT lesen muss (spart Token und vermeidet Fehler)
IGNORE_DIRS = {
    '.git', 
    '__pycache__', 
    '.obsidian', 
    'venv', 
    '.venv', 
    'node_modules', 
    'graphics',  # Ignoriert Ordner mit Bildern/Assets
    'services/__pycache__'
}

# Dateien, die ignoriert werden sollen (inklusive der Ausgabedatei selbst)
IGNORE_FILES = {OUTPUT_FILE, '.gitignore', 'Google Kalender Client ID.txt'}

# Erlaubte Dateiendungen, deren Inhalt textbasiert ist
ALLOWED_EXTENSIONS = {'.py', '.txt', '.md', '.json', '.yaml', '.yml', '.ini', '.cfg'}

def generate_context():
    current_dir = os.getcwd()
    print(f"Starte Analyse im Verzeichnis: {current_dir}")
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as outfile:
        # Einleitender Header für die KI
        outfile.write("==================================================\n")
        outfile.write("PROJEKT-KONTEXT FÜR KI-AUSWERTUNG\n")
        outfile.write(f"Verzeichnis: {os.path.basename(current_dir)}\n")
        outfile.write("==================================================\n\n")
        
        for root, dirs, files in os.walk(current_dir):
            # Ignorierte Ordner direkt überspringen
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            
            for file in files:
                if file in IGNORE_FILES:
                    continue
                
                # Prüfen, ob die Dateiendung relevant ist
                _, ext = os.path.splitext(file)
                if ext.lower() not in ALLOWED_EXTENSIONS:
                    continue
                
                # Relativen Pfad für die KI-Übersicht berechnen
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, current_dir)
                
                print(f"Füge hinzu: {rel_path}")
                
                # Datei-Header im Dokument erstellen
                outfile.write(f"// FILE: {rel_path}\n")
                outfile.write("-" * 40 + "\n")
                
                # Inhalt einlesen und schreiben
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as infile:
                        content = infile.read()
                        outfile.write(content)
                except Exception as e:
                    outfile.write(f"[FEHLER BEIM LESEN DER DATEI: {str(e)}]\n")
                
                outfile.write("\n\n" + "="*40 + "\n\n")
                
    print(f"\nFertig! Die Datei '{OUTPUT_FILE}' wurde erfolgreich erstellt.")

if __name__ == "__main__":
    generate_context()
