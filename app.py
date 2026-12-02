# Run using: python -m streamlit run app.py

import sqlite3
from datetime import date
import pandas as pd
import streamlit as st

# -------------------- PAGE DESIGN --------------------
st.set_page_config(page_title="DiabetesCare | Patient Manager", page_icon="🩺", layout="wide")

st.markdown("""
<style>
    .main {background-color: #f7fafc;}
    .block-container {padding-top: 2rem; padding-bottom: 2rem;}
    div[data-testid="stMetric"] {background: white; padding: 16px; border-radius: 12px;
        border: 1px solid #e5eaf0;}
    div.stButton > button, div.stFormSubmitButton > button {border-radius: 9px; font-weight: 600;}
</style>
""", unsafe_allow_html=True)

DB_NAME = "diabetes_db.sqlite"

# -------------------- DATABASE CONNECTION --------------------
def get_connection():
    # Connect to the SQLite database and enable foreign-key rules.
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def setup_database():
    # Create the Lab 9 tables only if they do not already exist.
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""CREATE TABLE IF NOT EXISTS patients (
            patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            age INTEGER NOT NULL,
            gender TEXT NOT NULL,
            bmi REAL NOT NULL,
            family_history TEXT NOT NULL
        )""")
        cur.execute("""CREATE TABLE IF NOT EXISTS risk_assessments (
            assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            glucose_level REAL NOT NULL,
            hba1c_level REAL NOT NULL,
            risk_level TEXT NOT NULL,
            assessment_date TEXT NOT NULL,
            recommendation TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
        )""")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


# -------------------- DATABASE FUNCTIONS --------------------
def add_patient(name, age, gender, bmi, family_history, glucose, hba1c,
                risk, assessment_date, recommendation):
    conn = get_connection()
    cur = conn.cursor()
    try:
        # Insert the patient first, then use its ID for the assessment.
        cur.execute("INSERT INTO patients (name, age, gender, bmi, family_history) VALUES (?, ?, ?, ?, ?)",
                    (name, age, gender, bmi, family_history))
        patient_id = cur.lastrowid
        cur.execute("""INSERT INTO risk_assessments
            (patient_id, glucose_level, hba1c_level, risk_level, assessment_date, recommendation)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (patient_id, glucose, hba1c, risk, str(assessment_date), recommendation))
        conn.commit()
        return patient_id
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def get_patients(search_text="", risk_filter="All", min_age=0, max_age=120):
    conn = get_connection()
    cur = conn.cursor()
    try:
        # JOIN combines patient details with their diabetes assessment.
        query = """SELECT p.patient_id, p.name, p.age, p.gender, p.bmi,
                    p.family_history, r.glucose_level, r.hba1c_level,
                    r.risk_level, r.assessment_date, r.recommendation
                    FROM patients p LEFT JOIN risk_assessments r
                    ON p.patient_id = r.patient_id
                    WHERE p.age BETWEEN ? AND ? AND p.name LIKE ?"""
        values = [min_age, max_age, f"%{search_text}%"]
        if risk_filter != "All":
            query += " AND r.risk_level = ?"
            values.append(risk_filter)
        query += " ORDER BY p.patient_id"
        cur.execute(query, tuple(values))
        rows = cur.fetchall()
        columns = ["Patient ID", "Name", "Age", "Gender", "BMI", "Family History",
                   "Glucose", "HbA1c", "Risk Level", "Assessment Date", "Recommendation"]
        return pd.DataFrame(rows, columns=columns)
    finally:
        cur.close()
        conn.close()


def get_patient(patient_id):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""SELECT p.name, p.age, p.gender, p.bmi, p.family_history,
                    r.glucose_level, r.hba1c_level, r.risk_level,
                    r.assessment_date, r.recommendation
                    FROM patients p LEFT JOIN risk_assessments r
                    ON p.patient_id = r.patient_id WHERE p.patient_id = ?""", (patient_id,))
        return cur.fetchone()
    finally:
        cur.close()
        conn.close()


def update_patient(patient_id, name, age, gender, bmi, family_history,
                   glucose, hba1c, risk, assessment_date, recommendation):
    conn = get_connection()
    cur = conn.cursor()
    try:
        # Update the patient and the linked assessment using the selected ID.
        cur.execute("""UPDATE patients SET name=?, age=?, gender=?, bmi=?, family_history=?
                    WHERE patient_id=?""",
                    (name, age, gender, bmi, family_history, patient_id))
        cur.execute("""UPDATE risk_assessments SET glucose_level=?, hba1c_level=?, risk_level=?,
                    assessment_date=?, recommendation=? WHERE patient_id=?""",
                    (glucose, hba1c, risk, str(assessment_date), recommendation, patient_id))
        conn.commit()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def delete_patient(patient_id):
    conn = get_connection()
    cur = conn.cursor()
    try:
        # ON DELETE CASCADE also removes the linked assessment.
        cur.execute("DELETE FROM patients WHERE patient_id = ?", (patient_id,))
        deleted = cur.rowcount
        conn.commit()
        return deleted
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


# Create the tables before showing the application.
setup_database()

# -------------------- APPLICATION HEADER --------------------
st.title("🩺 DiabetesCare")
st.write("### Patient & Risk Assessment Management")
st.caption("A simple healthcare record management application | MCA411-2 Python Programming")

# Dashboard metrics
all_records = get_patients()
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Patients", len(all_records))
col2.metric("High Risk", int((all_records["Risk Level"] == "High").sum()) if not all_records.empty else 0)
col3.metric("Moderate Risk", int((all_records["Risk Level"] == "Moderate").sum()) if not all_records.empty else 0)
col4.metric("Low Risk", int((all_records["Risk Level"] == "Low").sum()) if not all_records.empty else 0)

st.divider()

# Tabs provide navigation between CRUD operations.
create_tab, read_tab, update_tab, delete_tab = st.tabs(
    ["➕ Create Patient", "📋 View & Search", "✏️ Update Patient", "🗑️ Delete Patient"]
)

# -------------------- CREATE --------------------
with create_tab:
    st.subheader("Register a New Patient")
    st.write("Enter patient details and the latest risk assessment.")
    with st.form("create_patient_form"):
        c1, c2 = st.columns(2)
        with c1:
            name = st.text_input("Patient Name")
            age = st.number_input("Age", min_value=1, max_value=120, value=25)
            gender = st.selectbox("Gender", ["Female", "Male", "Other"])
            bmi = st.number_input("BMI", min_value=1.0, max_value=100.0, value=22.5, step=0.1)
            family_history = st.selectbox("Family History of Diabetes", ["No", "Yes"])
        with c2:
            glucose = st.number_input("Blood Glucose Level", min_value=1.0, max_value=600.0, value=100.0, step=1.0)
            hba1c = st.number_input("HbA1c Level", min_value=1.0, max_value=20.0, value=5.5, step=0.1)
            risk = st.selectbox("Risk Level", ["Low", "Moderate", "High"])
            assessment_date = st.date_input("Assessment Date", value=date.today())
            recommendation = st.text_input("Recommendation", value="Maintain a healthy lifestyle")
        submitted = st.form_submit_button("Save Patient Record", type="primary", use_container_width=True)

    if submitted:
        if not name.strip():
            st.error("Please enter the patient's name.")
        else:
            try:
                new_id = add_patient(name.strip(), age, gender, bmi, family_history,
                                     glucose, hba1c, risk, assessment_date, recommendation.strip())
                st.success(f"Patient record added successfully! Patient ID: {new_id}")
                st.balloons()
            except Exception as e:
                st.error(f"Unable to save record: {e}")

# -------------------- READ --------------------
with read_tab:
    st.subheader("Patient Records")
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        search_text = st.text_input("Search by patient name", key="read_search")
    with f2:
        risk_filter = st.selectbox("Filter by risk", ["All", "Low", "Moderate", "High"])
    with f3:
        age_range = st.slider("Age range", 1, 120, (1, 120))

    records = get_patients(search_text, risk_filter, age_range[0], age_range[1])
    st.caption(f"Showing {len(records)} matching record(s)")
    if records.empty:
        st.info("No patient records found. Try changing the search or filters.")
    else:
        st.dataframe(records, use_container_width=True, hide_index=True)
        st.download_button("Download records as CSV", records.to_csv(index=False),
                           file_name="diabetes_patient_records.csv", mime="text/csv")

# -------------------- UPDATE --------------------
with update_tab:
    st.subheader("Update Patient Details")
    current_records = get_patients()
    if current_records.empty:
        st.info("No patients are available to update.")
    else:
        patient_ids = current_records["Patient ID"].astype(int).tolist()
        selected_update_id = st.selectbox("Select Patient ID", patient_ids, key="update_id")
        details = get_patient(selected_update_id)
        if details:
            with st.form("update_patient_form"):
                c1, c2 = st.columns(2)
                with c1:
                    up_name = st.text_input("Patient Name", value=details[0] or "")
                    up_age = st.number_input("Age", min_value=1, max_value=120, value=int(details[1] or 25))
                    gender_options = ["Female", "Male", "Other"]
                    up_gender = st.selectbox("Gender", gender_options,
                        index=gender_options.index(details[2]) if details[2] in gender_options else 0)
                    up_bmi = st.number_input("BMI", min_value=1.0, max_value=100.0,
                        value=float(details[3] or 22.5), step=0.1)
                    history_options = ["No", "Yes"]
                    up_history = st.selectbox("Family History", history_options,
                        index=history_options.index(details[4]) if details[4] in history_options else 0)
                with c2:
                    up_glucose = st.number_input("Blood Glucose", min_value=1.0, max_value=600.0,
                        value=float(details[5] or 100), step=1.0)
                    up_hba1c = st.number_input("HbA1c", min_value=1.0, max_value=20.0,
                        value=float(details[6] or 5.5), step=0.1)
                    risk_options = ["Low", "Moderate", "High"]
                    up_risk = st.selectbox("Risk Level", risk_options,
                        index=risk_options.index(details[7]) if details[7] in risk_options else 0)
                    try:
                        saved_date = date.fromisoformat(details[8]) if details[8] else date.today()
                    except ValueError:
                        saved_date = date.today()
                    up_date = st.date_input("Assessment Date", value=saved_date)
                    up_recommendation = st.text_input("Recommendation", value=details[9] or "")
                update_submit = st.form_submit_button("Update Record", type="primary", use_container_width=True)
            if update_submit:
                if not up_name.strip():
                    st.error("Patient name cannot be empty.")
                else:
                    try:
                        update_patient(selected_update_id, up_name.strip(), up_age, up_gender,
                                       up_bmi, up_history, up_glucose, up_hba1c,
                                       up_risk, up_date, up_recommendation.strip())
                        st.success(f"Patient ID {selected_update_id} updated successfully.")
                    except Exception as e:
                        st.error(f"Unable to update record: {e}")

# -------------------- DELETE --------------------
with delete_tab:
    st.subheader("Delete Patient Record")
    delete_records = get_patients()
    if delete_records.empty:
        st.info("No patient records are available to delete.")
    else:
        delete_ids = delete_records["Patient ID"].astype(int).tolist()
        selected_delete_id = st.selectbox("Select Patient ID to delete", delete_ids, key="delete_id")
        selected_row = delete_records[delete_records["Patient ID"] == selected_delete_id].iloc[0]
        st.warning(f"You selected: **{selected_row['Name']}** (Patient ID: {selected_delete_id})")
        confirm_delete = st.checkbox("I confirm that I want to delete this patient and linked assessment.")
        if st.button("Delete Patient", type="primary", disabled=not confirm_delete):
            try:
                count = delete_patient(selected_delete_id)
                if count:
                    st.success("Patient and linked assessment deleted successfully.")
                else:
                    st.error("No patient found with that ID.")
            except Exception as e:
                st.error(f"Unable to delete record: {e}")

st.divider()
st.caption("Educational lab application. Risk categories are entered as records and are not a medical diagnosis.")
