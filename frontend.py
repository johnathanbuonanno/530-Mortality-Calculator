import streamlit as st
from predict_helper import predict_from_payload

st.set_page_config(
    page_title="Trauma Mortality Risk Predictor",
    page_icon="🩺",
    layout="wide",
)

# default values so the buttons in the sidebar can overwrite stuff
defaults = {
    "age": 50,
    "sex": "Male",
    "trauma_level": "Level I (Minor)",
    "mechanism": "Fall",
    "gcs_motor": 6,
    "alcohol_use_disorder": False,
    "cirrhosis": False,
    "heart_failure": False,
    "current_smoker": False,
    "chemo_cancer": False,
    "dementia": False,
    "diabetes": False,
    "hypertension": False,
    "substance_abuse_disorder": False,
}

for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

st.title("🩺 Trauma Mortality Risk Calculator")
st.write("Simple demo for predicting mortality risk in trauma patients.")

left, right = st.columns(2)

with left:
    st.header("Patient & injury")

    age = st.number_input(
        "Age (years)",
        min_value=0,
        max_value=120,
        value=st.session_state.age,
        key="age",
    )

    sex = st.radio("Sex", options=["Male", "Female"], key="sex")

    trauma_level_label = st.selectbox(
        "Trauma center verification level",
        options=[
            "Level I (Minor)",
            "Level II (Moderate)",
            "Level III (Severe)",
            "Level IV (Critical)",
        ],
        key="trauma_level",
    )

    mechanism = st.selectbox(
        "Mechanism of injury",
        options=[
            "Fall",
            "Motor Vehicle Collision",
            "Motorcycle Crash",
            "Pedestrian Struck",
            "Firearm",
            "Stabbing",
            "Other",
        ],
        key="mechanism",
    )

    gcs_motor = st.select_slider(
        "GCS motor score (1 = no response, 6 = obeys commands)",
        options=[1, 2, 3, 4, 5, 6],
        value=st.session_state.gcs_motor,
        key="gcs_motor",
    )

with right:
    st.header("Pre-existing conditions")

    alcohol_use_disorder = st.checkbox(
        "Alcohol use disorder", key="alcohol_use_disorder"
    )
    cirrhosis = st.checkbox("Cirrhosis", key="cirrhosis")
    heart_failure = st.checkbox("Congestive heart failure", key="heart_failure")
    current_smoker = st.checkbox("Current smoker", key="current_smoker")
    chemo_cancer = st.checkbox(
        "Receiving chemotherapy for cancer", key="chemo_cancer"
    )
    dementia = st.checkbox("Dementia", key="dementia")
    diabetes = st.checkbox("Diabetes mellitus", key="diabetes")
    hypertension = st.checkbox("Hypertension", key="hypertension")
    substance_abuse_disorder = st.checkbox(
        "Substance abuse disorder", key="substance_abuse_disorder"
    )

if st.button("Calculate mortality risk", type="primary"):
    level_map = {
        "Level I (Minor)": "I",
        "Level II (Moderate)": "II",
        "Level III (Severe)": "III",
        "Level IV (Critical)": "IV",
    }
    trauma_level_code = level_map.get(trauma_level_label, "III")

    conds = []
    if alcohol_use_disorder:
        conds.append("Alcohol Use Disorder")
    if cirrhosis:
        conds.append("Cirrhosis")
    if heart_failure:
        conds.append("Congestive Heart Failure")
    if current_smoker:
        conds.append("Current Smoker")
    if chemo_cancer:
        conds.append("Receiving Chemotherapy for Cancer")
    if dementia:
        conds.append("Dementia")
    if diabetes:
        conds.append("Diabetes Mellitus")
    if hypertension:
        conds.append("Hypertension")
    if substance_abuse_disorder:
        conds.append("Substance Abuse Disorder")

    payload = {
        "age": age,
        "sex": sex,
        "trauma_level": trauma_level_code,
        "mechanism": mechanism,
        "gcs_motor": gcs_motor,
        "conditions": conds,
    }

    try:
        result = predict_from_payload(payload)
    except Exception as e:
        st.error(f"Prediction error: {e}")
        result = None

    if result is not None:
        prob = result["probability"]
        risk_cat = result["risk_category"]
        risk_pct = prob * 100

        st.header("Results")

        col_a, col_b, col_c = st.columns(3)

        with col_a:
            st.metric("Predicted mortality risk", f"{risk_pct:.1f}%")

        with col_b:
            label = risk_cat.upper()
            if risk_cat == "low":
                delta = "🟢"
            elif risk_cat == "moderate":
                delta = "🟡"
            else:
                delta = "🔴"
            st.metric("Risk level", label, delta=delta)

        with col_c:
            n_conds = sum(
                [
                    alcohol_use_disorder,
                    cirrhosis,
                    heart_failure,
                    current_smoker,
                    chemo_cancer,
                    dementia,
                    diabetes,
                    hypertension,
                    substance_abuse_disorder,
                ]
            )
            st.metric("Number of conditions", str(n_conds))

        st.progress(min(risk_pct / 100.0, 1.0))
        st.caption(f"Model probability: {risk_pct:.1f}%")

        st.subheader("Risk factors (based on inputs)")

        factors = []
        if age >= 65:
            factors.append(f"Older age ({age} years)")
        if trauma_level_label in ["Level III (Severe)", "Level IV (Critical)"]:
            factors.append(f"Higher trauma level ({trauma_level_label})")
        factors.append(f"GCS motor score: {gcs_motor}")
        if mechanism != "Other":
            factors.append(f"Mechanism: {mechanism}")
        if alcohol_use_disorder:
            factors.append("Alcohol use disorder")
        if cirrhosis:
            factors.append("Cirrhosis")
        if heart_failure:
            factors.append("Congestive heart failure")
        if current_smoker:
            factors.append("Current smoker")
        if chemo_cancer:
            factors.append("Chemotherapy for cancer")
        if dementia:
            factors.append("Dementia")
        if diabetes:
            factors.append("Diabetes mellitus")
        if hypertension:
            factors.append("Hypertension")
        if substance_abuse_disorder:
            factors.append("Substance abuse disorder")

        for f in factors:
            st.write("- " + f)

        st.subheader("Notes")
        st.write(
            "This is a course project model and not a clinical tool. "
            "The prediction is based only on the fields shown on this page."
        )

with st.sidebar:
    st.header("About")
    st.write(
        "Tiny web app for BMI 530: mortality prediction in trauma patients "
        "using demographics, mechanism, GCS motor, and pre-existing conditions."
    )

    st.write("You can load some preset examples below.")

    if st.button("Example: elderly MVC, GCS 3, CHF & HTN"):
        st.session_state.age = 78
        st.session_state.sex = "Male"
        st.session_state.trauma_level = "Level III (Severe)"
        st.session_state.mechanism = "Motor Vehicle Collision"
        st.session_state.gcs_motor = 3
        st.session_state.heart_failure = True
        st.session_state.hypertension = True
        st.session_state.cirrhosis = False
        st.session_state.dementia = False
        st.session_state.alcohol_use_disorder = False
        st.session_state.current_smoker = False
        st.session_state.chemo_cancer = False
        st.session_state.diabetes = False
        st.session_state.substance_abuse_disorder = False
        st.rerun()

    if st.button("Example: young fall, GCS 6, no conditions"):
        st.session_state.age = 25
        st.session_state.sex = "Female"
        st.session_state.trauma_level = "Level I (Minor)"
        st.session_state.mechanism = "Fall"
        st.session_state.gcs_motor = 6
        st.session_state.heart_failure = False
        st.session_state.hypertension = False
        st.session_state.cirrhosis = False
        st.session_state.dementia = False
        st.session_state.alcohol_use_disorder = False
        st.session_state.current_smoker = False
        st.session_state.chemo_cancer = False
        st.session_state.diabetes = False
        st.session_state.substance_abuse_disorder = False
        st.rerun()
