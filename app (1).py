
import os
import json
import shutil
import tempfile
import streamlit as st
from sqlalchemy.orm import Session

from database import SessionLocal, engine, Base
import models
import auth

from agents.resume_parser import analyze_resume
from agents.skill_gap_agent import analyze_skill_gap, get_gemini_skill_guidance
from agents.career_agent import generate_roadmap, handle_chat_guidance
from agents.interview_agent import generate_interview_prep
from agents.report_agent import generate_pdf_report

# Create database tables
Base.metadata.create_all(bind=engine)

UPLOAD_DIR = "./uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

st.set_page_config(
    page_title="Career Recommendation System",
    page_icon="🎯",
    layout="wide"
)

# ---------------- SESSION STATE ----------------

if "user" not in st.session_state:
    st.session_state.user = None

if "page" not in st.session_state:
    st.session_state.page = "Home"


# ---------------- DATABASE HELPERS ----------------

def get_db():
    return SessionLocal()


def login_user(email, password):
    db = get_db()
    try:
        user = db.query(models.User).filter(
            models.User.email == email
        ).first()

        if not user:
            return None, "User not found."

        if not auth.verify_password(password, user.password_hash):
            return None, "Incorrect email or password."

        return user, None
    finally:
        db.close()


def register_user(name, email, password):
    db = get_db()
    try:
        existing = db.query(models.User).filter(
            models.User.email == email
        ).first()

        if existing:
            return False, "Email already registered."

        hashed = auth.get_password_hash(password)

        user = models.User(
            name=name,
            email=email,
            password_hash=hashed
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return True, "Registration successful."
    except Exception as e:
        db.rollback()
        return False, str(e)
    finally:
        db.close()


# ---------------- SIDEBAR ----------------

with st.sidebar:
    st.title("🎯 Career AI")

    if st.session_state.user:
        user = st.session_state.user

        st.success(f"Logged in as\n{user.name}")

        if st.button("🏠 Home", use_container_width=True):
            st.session_state.page = "Home"

        if st.button("📄 Resume Analysis", use_container_width=True):
            st.session_state.page = "Resume Analysis"

        if st.button("💬 Career Chat", use_container_width=True):
            st.session_state.page = "Career Chat"

        if st.button("🎤 Interview Prep", use_container_width=True):
            st.session_state.page = "Interview Prep"

        if st.button("📑 Download Report", use_container_width=True):
            st.session_state.page = "Report"

        st.divider()

        if st.button("Logout", use_container_width=True):
            st.session_state.user = None
            st.session_state.page = "Home"
            st.rerun()


# ---------------- AUTH PAGE ----------------

if not st.session_state.user:

    st.title("🎯 Career Recommendation System")
    st.write("AI-powered resume analysis and career guidance platform.")

    login_tab, register_tab = st.tabs(["🔐 Login", "📝 Register"])

    with login_tab:
        st.subheader("Login")

        email = st.text_input("Email", key="login_email")
        password = st.text_input(
            "Password",
            type="password",
            key="login_password"
        )

        if st.button("Login", type="primary"):
            if not email or not password:
                st.error("Please enter email and password.")
            else:
                user, error = login_user(email, password)

                if error:
                    st.error(error)
                else:
                    st.session_state.user = user
                    st.session_state.page = "Home"
                    st.success("Login successful!")
                    st.rerun()

    with register_tab:
        st.subheader("Create Account")

        name = st.text_input("Name", key="register_name")
        email = st.text_input("Email", key="register_email")
        password = st.text_input(
            "Password",
            type="password",
            key="register_password"
        )

        if st.button("Register", type="primary"):
            if not name or not email or not password:
                st.error("All fields are required.")
            else:
                success, message = register_user(
                    name,
                    email,
                    password
                )

                if success:
                    st.success(message + " Please login.")
                else:
                    st.error(message)

    st.stop()


# ---------------- LOGGED-IN USER ----------------

user = st.session_state.user

# ---------------- HOME ----------------

if st.session_state.page == "Home":

    st.title(f"Welcome, {user.name}! 👋")

    st.markdown("""
    ### 🚀 AI Career Recommendation System

    Upload your resume and get:

    - 📊 ATS score
    - 🧠 Extracted skills
    - 🎯 Recommended career role
    - 📈 Skill-gap analysis
    - 📚 Personalized learning path
    - 🗺️ Career roadmap
    - 💬 AI career advisor
    - 🎤 Interview preparation
    - 📑 Career report
    """)

    st.info("Start by opening **Resume Analysis** from the sidebar.")


# ---------------- RESUME ANALYSIS ----------------

elif st.session_state.page == "Resume Analysis":

    st.title("📄 Resume Analysis")

    uploaded_file = st.file_uploader(
        "Upload your resume (PDF only)",
        type=["pdf"]
    )

    if uploaded_file is not None:

        if st.button("🚀 Analyze Resume", type="primary"):

            file_path = os.path.join(
                UPLOAD_DIR,
                f"user_{user.id}_{uploaded_file.name}"
            )

            try:
                with open(file_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())

                with st.spinner("Analyzing your resume..."):

                    # 1. Resume parser
                    parse_result = analyze_resume(file_path)

                    # 2. Skill gap analysis
                    gap_results = analyze_skill_gap(
                        parse_result["skills_extracted"]
                    )

                    # 3. Find best role
                    top_role = "Fullstack Developer"
                    max_match = -1

                    for role, analytics in gap_results.items():
                        if analytics["match_percentage"] > max_match:
                            max_match = analytics["match_percentage"]
                            top_role = role

                    top_gap = gap_results[top_role]
                    missing_skills = top_gap["missing_skills"]

                    # 4. Gemini learning pathway
                    learning_path = get_gemini_skill_guidance(
                        user_skills=parse_result["skills_extracted"],
                        role=top_role,
                        missing_skills=missing_skills
                    )

                    # 5. Career roadmap
                    roadmap = generate_roadmap(
                        top_role,
                        missing_skills
                    )

                    # Save results
                    db = get_db()

                    try:
                        db_analysis = models.ResumeAnalysis(
                            user_id=user.id,
                            filename=uploaded_file.name,
                            ats_score=parse_result["ats_score"],
                            words=parse_result["words"],
                            skills_extracted=", ".join(
                                parse_result["skills_extracted"]
                            )
                        )

                        db.add(db_analysis)

                        db_rec = models.CareerRecommendation(
                            user_id=user.id,
                            recommended_role=top_role,
                            match_percentage=max_match,
                            missing_skills=", ".join(
                                missing_skills
                            ),
                            learning_path=json.dumps(
                                learning_path
                            ),
                            roadmap=roadmap
                        )

                        db.add(db_rec)
                        db.commit()

                    finally:
                        db.close()

                st.success("Resume analyzed successfully!")

                col1, col2, col3 = st.columns(3)

                with col1:
                    st.metric(
                        "ATS Score",
                        parse_result["ats_score"]
                    )

                with col2:
                    st.metric(
                        "Words",
                        parse_result["words"]
                    )

                with col3:
                    st.metric(
                        "Match %",
                        max_match
                    )

                st.subheader("🧠 Skills Extracted")
                st.write(
                    ", ".join(parse_result["skills_extracted"])
                )

                st.subheader("🎯 Recommended Career")
                st.success(top_role)

                st.subheader("❌ Missing Skills")

                for skill in missing_skills:
                    st.write(f"• {skill}")

                st.subheader("📚 Learning Path")

                if isinstance(learning_path, list):
                    for item in learning_path:
                        st.write(f"• {item}")
                else:
                    st.write(learning_path)

                st.subheader("🗺️ Career Roadmap")
                st.write(roadmap)

            except Exception as e:
                st.error("Resume analysis failed.")
                st.exception(e)


# ---------------- CAREER CHAT ----------------

elif st.session_state.page == "Career Chat":

    st.title("💬 AI Career Advisor")

    db = get_db()

    try:
        chats = db.query(models.ChatHistory).filter(
            models.ChatHistory.user_id == user.id
        ).order_by(
            models.ChatHistory.timestamp.asc()
        ).all()

        for chat in chats:
            role = "user" if chat.sender == "user" else "assistant"

            with st.chat_message(role):
                st.write(chat.message)

    finally:
        db.close()

    message = st.chat_input("Ask your career question...")

    if message:

        db = get_db()

        try:
            user_msg = models.ChatHistory(
                user_id=user.id,
                sender="user",
                message=message
            )

            db.add(user_msg)
            db.commit()

            history_records = db.query(
                models.ChatHistory
            ).filter(
                models.ChatHistory.user_id == user.id
            ).order_by(
                models.ChatHistory.timestamp.asc()
            ).all()

            history_list = [
                {
                    "sender": r.sender,
                    "message": r.message
                }
                for r in history_records
            ]

            response_text = handle_chat_guidance(
                message,
                history_list
            )

            agent_msg = models.ChatHistory(
                user_id=user.id,
                sender="advisor",
                message=response_text
            )

            db.add(agent_msg)
            db.commit()

        except Exception as e:
            db.rollback()
            st.error("Chat failed.")
            st.exception(e)

        finally:
            db.close()

        st.rerun()


# ---------------- INTERVIEW PREP ----------------

elif st.session_state.page == "Interview Prep":

    st.title("🎤 Interview Preparation")

    db = get_db()

    try:
        rec = db.query(
            models.CareerRecommendation
        ).filter(
            models.CareerRecommendation.user_id == user.id
        ).order_by(
            models.CareerRecommendation.created_at.desc()
        ).first()

        if not rec:
            st.warning(
                "Please upload and analyze your resume first."
            )
        else:
            missing = [
                s.strip()
                for s in rec.missing_skills.split(",")
                if s.strip()
            ]

            if st.button(
                "Generate Interview Questions",
                type="primary"
            ):
                with st.spinner("Generating questions..."):

                    qna_list = generate_interview_prep(
                        rec.recommended_role,
                        missing
                    )

                st.success(
                    f"Interview preparation for {rec.recommended_role}"
                )

                if isinstance(qna_list, list):
                    for i, item in enumerate(qna_list, 1):
                        st.markdown(f"### Question {i}")

                        if isinstance(item, dict):
                            st.write(item)
                        else:
                            st.write(item)
                else:
                    st.write(qna_list)

    except Exception as e:
        st.error("Interview preparation failed.")
        st.exception(e)

    finally:
        db.close()


# ---------------- REPORT ----------------

elif st.session_state.page == "Report":

    st.title("📑 Career Report")

    db = get_db()

    try:
        analysis = db.query(
            models.ResumeAnalysis
        ).filter(
            models.ResumeAnalysis.user_id == user.id
        ).order_by(
            models.ResumeAnalysis.created_at.desc()
        ).first()

        rec = db.query(
            models.CareerRecommendation
        ).filter(
            models.CareerRecommendation.user_id == user.id
        ).order_by(
            models.CareerRecommendation.created_at.desc()
        ).first()

        if not analysis or not rec:
            st.warning(
                "Please analyze your resume first."
            )
        else:

            if st.button(
                "📥 Generate PDF Report",
                type="primary"
            ):

                try:
                    learning_path = json.loads(
                        rec.learning_path
                    )
                except Exception:
                    learning_path = [
                        step.strip()
                        for step in rec.learning_path.split("\n")
                        if step
                    ]

                skills = [
                    s.strip()
                    for s in analysis.skills_extracted.split(",")
                    if s.strip()
                ]

                missing = [
                    s.strip()
                    for s in rec.missing_skills.split(",")
                    if s.strip()
                ]

                with st.spinner("Generating report..."):

                    qna_list = generate_interview_prep(
                        rec.recommended_role,
                        missing
                    )

                    temp_pdf = tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=".pdf"
                    )

                    temp_pdf.close()

                    success = generate_pdf_report(
                        filename=temp_pdf.name,
                        user_name=user.name,
                        ats_score=analysis.ats_score,
                        skills=skills,
                        role=rec.recommended_role,
                        match_pct=rec.match_percentage,
                        missing=missing,
                        learning_path=learning_path,
                        roadmap_text=rec.roadmap,
                        interview_prep=qna_list
                    )

                if success and os.path.exists(temp_pdf.name):

                    with open(temp_pdf.name, "rb") as pdf_file:
                        st.download_button(
                            label="⬇️ Download Career Roadmap Report",
                            data=pdf_file.read(),
                            file_name="Career_Roadmap_Report.pdf",
                            mime="application/pdf"
                        )

                else:
                    st.error("Failed to generate PDF report.")

    except Exception as e:
        st.error("Report generation failed.")
        st.exception(e)

    finally:
        db.close()
