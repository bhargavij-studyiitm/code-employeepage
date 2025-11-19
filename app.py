import requests
import csv
from flask import Flask, render_template

from datetime import datetime




GOOGLE_SHEET_CSV_URL = 'https://docs.google.com/spreadsheets/d/e/2PACX-1vRWxYCp46X3bjAXYFrB0P7By8P8A4kDUkCSpkb09LnSr-NpeVBhbAE3ETgHvkpfszG_U8U9mApXZwmc/pub?gid=1235795060&single=true&output=csv'

app = Flask(__name__)




TEAM_NAME_MAP = {
    # --- BS DEGREE ---
    "POD Ops": "BS Degree - Support",
    "Portal": "BS Degree - Portal",
    "Tech & Data": "BS Degree - Tech and Data",
    "Course Instructor": "BS Degree - Instructors",
    "IIC": "BS Degree - IIC",
    "Student affairs": "BS Degree - Student Affairs",
    "CODE Chapter": "BS Degree - CODE Chapters",

    # --- NPTEL ---
    "NPTEL Support": "NPTEL - Support",
    "NPTEL Portal": "NPTEL - Portal",
    "Local chapter": "NPTEL - Local Chapter",
    "NPTEL Tech": "NPTEL - Tech",

    # --- WMT ---
    "Support": "WMT - Support and Portal",
    "Portal (WMT)": "WMT - Course Management",
    "Industry relationships & Outreach": "WMT - Industry Relationship",

    # --- OTHER CODE ---
    "School Connect Team": "School Connect",
    "Executive Education": "Executive Education",
    "Code ex/workshops": "Workshops",
    "ICMAI": "ICMAI",

    # --- FUNCTIONS ---
    "Accounts - CODE/NPTEL": "Accounts",
    "BS Degree Accounts": "Accounts",
    "CODE - Accounts": "Accounts",
    "CODE Marketing": "Marketing",
    "Marketing": "Marketing",
    "Text / Translation": "Translation and Transcription",
    "Text Transcription": "Translation and Transcription",
    "Translation": "Translation and Transcription",
    "LC + Exam": "Exam",
    "Exams + Soft skill": "Exam",
    "Studio Team": "Studio",
    "CSR": "CSR",

    # --- TECH/DEV TEAMS ---
    "Dev": "Tech team",
    "Developer": "Tech team",
    "CODE - Development": "Tech team",
    "SEEK": "SEEK",
    "Workflow": "Workflow"
}


def get_employee_data():
    """
    Fetches employee data from the Google Sheet and processes columns
    including 'Program names' and 'Team Names' directly.
    """
    employee_list = []
    try:
        response = requests.get(GOOGLE_SHEET_CSV_URL)
        response.raise_for_status()

        response.encoding = 'utf-8'
        csv_data = response.text

        reader = csv.DictReader(csv_data.splitlines())

        for row in reader:
            # ✅ --- Clean up text values ---
            for key, value in row.items():
                if isinstance(value, str):
                    row[key] = (
                        value.strip()
                        .replace('\r\n', '\n')
                        .replace('\r', '\n')
                        .replace("â€“", "–")
                        .replace("â€”", "—")
                        .replace("â€˜", "‘")
                        .replace("â€™", "’")
                        .replace("â€œ", "“")
                        .replace("â€�", "”")
                    )








                # Existing processing...
            years = int(row.get('yearsAtCODE', 0) or 0)

                # Assign badge if 1–10 years
            if years >= 0 :
                row['badgeURL'] = f"/static/images/badges/badge{years}.jpg"
            else:
                row['badgeURL'] = None  # no badge
            # ✅ --- Handle employee photo ---
            if 'photoURL' in row and row['photoURL']:
                file_id = None
                try:
                    file_id = row['photoURL'].split('/d/')[1].split('/')[0]
                except IndexError:
                    try:
                        file_id = row['photoURL'].split('?id=')[1]
                    except IndexError:
                        file_id = None

                if file_id:
                    row['directPhotoURL'] = f"https://lh3.googleusercontent.com/d/{file_id}"
                else:
                    row['directPhotoURL'] = '/static/images/default-avatar.png'
            else:
                row['directPhotoURL'] = '/static/images/default-avatar.png'



            # ✅ --- Use dropdown values directly ---
            row['program'] = row.get('Program names', '').strip()
            row['team'] = row.get('Team Names', '').strip()



            original_team = row.get("teamname", "").strip()
            normalized_team = TEAM_NAME_MAP.get(original_team, original_team)
            row["normalized_teamname"] = normalized_team

            employee_list.append(row)

    except requests.exceptions.RequestException as e:
        print(f"Error fetching Google Sheet: {e}")
        return []

    return employee_list

@app.route('/')
def home():
    # 1. Fetch Data
    employees_unsorted = get_employee_data()
    
    # 2. Sort Data
    employees = sorted(employees_unsorted, key=lambda emp: emp.get('fullName', ''))

    # 3. Anniversary Logic
    celebrants = []
    today = datetime.now()

    for emp in employees:
        doj_str = emp.get('joinDate') 
        
        if doj_str: 
            try:
                # Ensure format matches your sheet (e.g., 25-09-2022)
                doj_date = datetime.strptime(doj_str, '%m/%d/%Y')
                
                # Check Day/Month match
                if doj_date.day == today.day and doj_date.month == today.month:
                    
                    years_completed = today.year - doj_date.year
                    
                    if years_completed > 0:
                        emp['new_years_count'] = years_completed
                        celebrants.append(emp)
                        
            except ValueError:
                continue 

    return render_template('index.html', employees=employees, celebrants=celebrants)

if __name__ == '__main__':
    app.run(debug=True)