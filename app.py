import streamlit as st
import os
from PIL import Image
import pytesseract
from pdf2image import convert_from_bytes
from groq import Groq
from dotenv import load_dotenv
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
import pandas as pd
import matplotlib.pyplot as plt
import io
import time
import re

# Load environment variables
load_dotenv()

# Set Tesseract path
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Initialize Groq client
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Session state initialization
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.profile = {}
    st.session_state.history = []
    st.session_state.users = {"user": {"password": "pass", "email": "user@example.com"}}  # Initial user

# Custom CSS for dark theme and seamless UI
st.markdown("""
    <style>
    .stApp {
        background-color: #1A1A2E;
        color: #E5E5E5;
    }
    .stButton > button {
        background-color: #FF4B4B;
        color: white;
        border-radius: 8px;
        padding: 10px 20px;
        font-weight: bold;
        border: none;
    }
    .stFileUploader {
        background-color: #16213E;
        border: 2px dashed #FF4B4B;
        border-radius: 8px;
        padding: 20px;
        color: #E5E5E5;
    }
    .stExpander {
        background-color: #16213E;
        border: 1px solid #2A2A4E;
        border-radius: 8px;
    }
    .stAlert {
        background-color: #2A2A4E;
        color: #E5E5E5;
        border-radius: 8px;
    }
    .sidebar .sidebar-content {
        background-color: #16213E;
        color: #E5E5E5;
    }
    .stDataFrame {
        background-color: #2A2A4E;
        color: #E5E5E5;
    }
    .stProgress .st-bo {
        background-color: #FF4B4B;
    }
    </style>
""", unsafe_allow_html=True)

# Authentication Pages
if not st.session_state.logged_in:
    st.title("🔒 Lab Test Analyzer")
    st.markdown("**Welcome! Sign up or log in to begin.**")
    st.markdown("---")

    # Toggle between Login and Signup
    page = st.radio("Select Action", ["Login", "Sign Up"], horizontal=True, index=0)

    if page == "Login":
        col1, col2 = st.columns([2, 1])
        with col1:
            username = st.text_input("Username", placeholder="Enter username", help="Default: user")
            password = st.text_input("Password", type="password", placeholder="Enter password", help="Default: pass")
            if st.button("Login 🚀"):
                if username in st.session_state.users and st.session_state.users[username]["password"] == password:
                    st.session_state.logged_in = True
                    st.success("Logged in! Redirecting...")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("Invalid username or password!")
        with col2:
            st.empty()  # Placeholder for symmetry
        st.markdown("Don't have an account? Switch to **Sign Up** above.")
    
    elif page == "Sign Up":
        col1, col2 = st.columns([2, 1])
        with col1:
            new_username = st.text_input("New Username", placeholder="Choose a username")
            new_password = st.text_input("New Password", type="password", placeholder="Choose a password")
            new_email = st.text_input("Email (Optional)", placeholder="e.g., user@example.com")
            if st.button("Sign Up ✅"):
                if new_username and new_password:
                    if new_username not in st.session_state.users:
                        st.session_state.users[new_username] = {"password": new_password, "email": new_email or "N/A"}
                        st.success(f"Account created for {new_username}! Switch to **Login** to proceed.")
                    else:
                        st.error("Username already exists!")
                else:
                    st.error("Please fill in username and password!")
        with col2:
            st.empty()  # Placeholder for symmetry
        st.markdown("Already have an account? Switch to **Login** above.")
else:
    # Sidebar
    with st.sidebar:
        st.header("🛠️ Options")
        with st.expander("👤 Add Profile (Optional)", expanded=False):
            age = st.number_input("Age", min_value=18, max_value=100, value=30)
            gender = st.selectbox("Gender", ["Male", "Female", "Other"])
            history = st.text_area("Medical History", placeholder="e.g., Type 2 diabetes, hypertension")
            if st.button("Save Profile"):
                st.session_state.profile = {"age": age, "gender": gender, "history": history}
                st.success("Profile saved!")

        st.markdown("---")
        st.header("📜 History")
        if st.session_state.history:
            df = pd.DataFrame(st.session_state.history)
            st.dataframe(df[["Upload Time", "Summary"]].style.set_properties(**{'font-size': '12px', 'color': '#E5E5E5'}), hide_index=True)
            if st.button("📈 Show Trends"):
                st.subheader("Glucose Trend")
                glucose_values = [h.get('glucose', 0) for h in st.session_state.history]
                fig, ax = plt.subplots(figsize=(4, 2.5))
                ax.plot(range(len(glucose_values)), glucose_values, marker='o', color='#FF4B4B')
                ax.set_xlabel("Analysis #")
                ax.set_ylabel("Glucose (mg/dL)")
                ax.tick_params(colors='#E5E5E5')
                ax.spines['bottom'].set_color('#E5E5E5')
                ax.spines['left'].set_color('#E5E5E5')
                ax.xaxis.label.set_color('#E5E5E5')
                ax.yaxis.label.set_color('#E5E5E5')
                fig.patch.set_facecolor('#16213E')
                ax.set_facecolor('#16213E')
                st.pyplot(fig)
        else:
            st.info("No history yet.")

        st.markdown("---")
        if st.button("🚪 Logout"):
            st.session_state.logged_in = False
            st.session_state.profile = {}
            st.session_state.history = []
            st.rerun()

    # Main Dashboard
    st.title("🏥 Lab Test Analyzer")
    st.markdown("**Upload your lab reports for instant AI-powered insights.**")
    st.markdown("---")

    # Upload Section
    uploaded_file = st.file_uploader("📤 Upload Report", type=["jpg", "png", "pdf"], help="Clear scans work best!")

    if uploaded_file is not None:
        with st.spinner("Analyzing..."):
            progress = st.progress(0)
            for i in range(100):
                time.sleep(0.02)
                progress.progress(i + 1)

            # Extract text
            extracted_text = ""
            if uploaded_file.type == "application/pdf":
                images = convert_from_bytes(uploaded_file.read())
                for image in images:
                    extracted_text += pytesseract.image_to_string(image) + "\n"
            else:
                image = Image.open(uploaded_file)
                extracted_text = pytesseract.image_to_string(image)

        if extracted_text.strip():
            with st.expander("📝 Extracted Text", expanded=False):
                st.text_area("Content", extracted_text, height=150)

            # Analysis
            st.header("🩺 Analysis Results")
            profile_info = f"User profile: Age {st.session_state.profile.get('age', 'N/A')}, Gender: {st.session_state.profile.get('gender', 'N/A')}, History: {st.session_state.profile.get('history', 'None')}. "
            prompt = profile_info + f"Analyze this lab test text: {extracted_text}"

            try:
                chat_completion = groq_client.chat.completions.create(
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a medical lab results analyzer. Summarize in bullet points, use **bold** for abnormalities, explain simply, and suggest next steps. Personalize if profile data is provided."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    model="llama-3.1-8b-instant",
                )
                results = chat_completion.choices[0].message.content
                st.markdown(results)

                # Store in history
                summary = results[:100] + "..."
                history_entry = {
                    "Upload Time": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
                    "Summary": summary,
                    "Full Results": results,
                    "Extracted Text": extracted_text,
                    "glucose": 120  # Placeholder
                }
                st.session_state.history.append(history_entry)

                # PDF Export
                st.markdown("---")
                if st.button("📥 Download PDF Report"):
                    pdf_buffer = io.BytesIO()
                    doc = SimpleDocTemplate(pdf_buffer, pagesize=letter)
                    styles = getSampleStyleSheet()
                    story = []

                    story.append(Paragraph("Lab Test Analysis Report", styles['Title']))
                    story.append(Spacer(1, 12))
                    story.append(Paragraph(f"Profile: {profile_info}", styles['Normal']))
                    story.append(Spacer(1, 12))
                    story.append(Paragraph("Extracted Text:", styles['Heading2']))
                    # Clean text: Replace multiple newlines and remove invalid <br> tags
                    cleaned_text = re.sub(r'\s+', ' ', extracted_text.replace('\n', ' ').strip())
                    story.append(Paragraph(cleaned_text, styles['Normal']))
                    story.append(Spacer(1, 12))
                    story.append(Paragraph("Analysis:", styles['Heading2']))
                    story.append(Paragraph(results.replace("\n", " "), styles['Normal']))  # Use space instead of <br>

                    if st.session_state.history:
                        recent_data = [[h["Upload Time"], h["Summary"]] for h in st.session_state.history[-3:]]
                        table = Table(recent_data)
                        table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                                                  ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                                                  ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                                  ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                                                  ('FONTSIZE', (0, 0), (-1, 0), 14),
                                                  ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                                                  ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                                                  ('GRID', (0, 0), (-1, -1), 1, colors.black)]))
                        story.append(Spacer(1, 12))
                        story.append(Paragraph("Recent History:", styles['Heading2']))
                        story.append(table)

                    doc.build(story)
                    pdf_buffer.seek(0)
                    st.download_button("Download Now", pdf_buffer, file_name="lab_analysis_report.pdf", mime="application/pdf")

                st.success("Analysis complete! 🎉")
            except Exception as e:
                st.error(f"Error: {str(e)}")
        else:
            st.warning("No text detected. Try a clearer file! ⚠️")

    # Footer
    st.markdown("---")
    st.caption("")