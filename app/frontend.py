import streamlit as st
import json
import requests
from database import RecruitmentDatabase

# ---------------------- PAGE CONFIG ----------------------
st.set_page_config(
    page_title="Recruitment Management System",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------------- LOAD CSS ----------------------
def load_css():
    with open("app/style.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

load_css()

# ---------------------- DATABASE INITIALIZATION ----------------------
@st.cache_resource
def get_database():
    return RecruitmentDatabase()

db = get_database()

# ---------------------- UTILITY FUNCTIONS ----------------------
def reset_recruitment():
    """Start a new recruitment process"""
    thread_id = db.generate_thread_id()
    db.create_thread(thread_id, "New Recruitment")
    st.session_state['thread_id'] = thread_id
    
    # Reset all session state variables
    reset_keys = [
        'show_jd', 'show_instructions', 'show_count_box', 'response_count',
        'proceed_buttons', 'clicked_improvise', 'jd_improvise',
        'clicked_proceed', 'get_details_state', 'details_data', 'jd_text',
        'job_title', 'company_name', 'requirements_str'
    ]
    
    for key in reset_keys:
        if key in st.session_state:
            if key == "response_count":
                st.session_state[key] = ""
            elif key == "details_data":
                st.session_state[key] = {"candidates": [], "meeting_details": {}}
            elif key in ["requirements_str"]:
                st.session_state[key] = ""
            else:
                st.session_state[key] = False

def load_thread(thread_id):
    """Load a specific recruitment thread"""
    st.session_state['thread_id'] = thread_id
    
    # Load thread info
    thread_info = db.get_thread(thread_id)
    if thread_info:
        st.session_state['job_title'] = thread_info['job_title'] or ""
        st.session_state['company_name'] = thread_info['company_name'] or ""
    
    # Load all thread data
    thread_data = db.get_all_thread_data(thread_id)
    
    # Restore session state from database
    st.session_state['requirements_str'] = thread_data.get('requirements_str', '')
    st.session_state['jd_text'] = thread_data.get('jd_text', '')
    st.session_state['response_count'] = thread_data.get('response_count', '')
    
    # Restore state flags
    st.session_state['show_jd'] = thread_data.get('show_jd') == 'True'
    st.session_state['show_instructions'] = thread_data.get('show_instructions') == 'True'
    st.session_state['show_count_box'] = thread_data.get('show_count_box') == 'True'
    st.session_state['proceed_buttons'] = thread_data.get('proceed_buttons') == 'True'
    
    get_details = thread_data.get('get_details_state', 'False')
    if get_details in ['True', 'done', 'fetching']:
        st.session_state['get_details_state'] = get_details
    else:
        st.session_state['get_details_state'] = False
    
    # Load details data if exists
    if thread_data.get('details_data'):
        st.session_state['details_data'] = json.loads(thread_data['details_data'])
    else:
        st.session_state['details_data'] = {"candidates": [], "meeting_details": {}}

def save_thread_state():
    """Save current thread state to database"""
    if 'thread_id' not in st.session_state:
        return
    
    thread_id = st.session_state['thread_id']
    
    # Save basic info
    if 'job_title' in st.session_state and 'company_name' in st.session_state:
        db.update_thread_info(
            thread_id,
            st.session_state.get('job_title', ''),
            st.session_state.get('company_name', '')
        )
        
        # Update title if job title exists
        if st.session_state.get('job_title'):
            title = f"{st.session_state['job_title']} - {st.session_state.get('company_name', 'Company')}"
            db.update_thread_title(thread_id, title)
    
    # Save all relevant data
    data_to_save = {
        'requirements_str': st.session_state.get('requirements_str', ''),
        'jd_text': st.session_state.get('jd_text', ''),
        'response_count': st.session_state.get('response_count', ''),
        'show_jd': str(st.session_state.get('show_jd', False)),
        'show_instructions': str(st.session_state.get('show_instructions', False)),
        'show_count_box': str(st.session_state.get('show_count_box', False)),
        'proceed_buttons': str(st.session_state.get('proceed_buttons', False)),
        'get_details_state': str(st.session_state.get('get_details_state', False)),
        'details_data': json.dumps(st.session_state.get('details_data', {}))
    }
    
    for key, value in data_to_save.items():
        db.save_thread_data(thread_id, key, value)

# ---------------------- SESSION STATE INITIALIZATION ----------------------
if 'thread_id' not in st.session_state:
    reset_recruitment()

if 'threads' not in st.session_state:
    st.session_state['threads'] = db.get_all_threads()

# Initialize other keys
keys = [
    'show_jd', 'show_instructions', 'show_count_box', 'response_count',
    'proceed_buttons', 'clicked_improvise', 'jd_improvise',
    'clicked_proceed', 'get_details_state', 'details_data',
    'job_title', 'company_name', 'requirements_str'
]

for key in keys:
    if key not in st.session_state:
        if key in ["response_count", "job_title", "company_name", "requirements_str"]:
            st.session_state[key] = ""
        elif key == "details_data":
            st.session_state[key] = {"candidates": [], "meeting_details": {}}
        else:
            st.session_state[key] = False

# ---------------------- SIDEBAR ----------------------
with st.sidebar:
    st.markdown("""
        <div class="sidebar-header">
            <h1>💼 Recruitments</h1>
        </div>
    """, unsafe_allow_html=True)
    
    if st.button("✨ New Recruitment Process", key="new_recruitment", use_container_width=True):
        reset_recruitment()
        st.rerun()
    
    st.markdown('<div class="thread-list-header">📋 Recruitment History</div>', unsafe_allow_html=True)
    
    # Refresh threads
    threads = db.get_all_threads()
    
    for tid, thread_info in threads.items():
        is_active = tid == st.session_state.get('thread_id')
        active_class = "active" if is_active else ""
        
        display_title = thread_info['title']
        job_title = thread_info.get('job_title', '')
        company = thread_info.get('company_name', '')
        
        # Create a button for each thread
        if st.button(
            f"{'📌' if is_active else '📄'} {display_title}",
            key=f"thread_{tid}",
            use_container_width=True
        ):
            load_thread(tid)
            st.rerun()

# ---------------------- HEADER ----------------------
st.markdown("""
    <div class="app-header">
        <h1>💼 Recruitment Management System</h1>
        <p>Streamline your hiring process with AI-powered job descriptions and automated candidate evaluation</p>
    </div>
""", unsafe_allow_html=True)

# ---------------------- JOB FORM ----------------------
with st.form(key="job_form"):
    st.markdown("### 📝 Create New Job Position")
    
    col1, col2 = st.columns(2)
    with col1:
        title = st.text_input(
            "Job Title",
            value=st.session_state.get('job_title', ''),
            placeholder="e.g., Senior Python Developer"
        )
    with col2:
        company_name = st.text_input(
            "Company Name",
            value=st.session_state.get('company_name', ''),
            placeholder="e.g., Tech Corp Inc."
        )
    
    requirements_str = st.text_area(
        "Requirements (JSON format)",
        value=st.session_state.get('requirements_str', ''),
        placeholder='{"skill": "Python", "experience": 2, "education": "Bachelor\'s"}',
        height=120
    )
    
    submit_button = st.form_submit_button(label="🎯 Create Job Position")

# Update session state with form values
if title:
    st.session_state['job_title'] = title
if company_name:
    st.session_state['company_name'] = company_name
if requirements_str:
    st.session_state['requirements_str'] = requirements_str

# placeholders
title_place = st.empty()
jd_placeholder = st.empty()
status_instruction = st.empty()
count_box_placeholder = st.empty()
button_placeholder = st.empty()
meeting_details_placeholder = st.empty()

# ---------------------- SUBMIT HANDLER ----------------------
if submit_button:
    try:
        # First, update thread title immediately
        if title and company_name:
            thread_title = f"{title} - {company_name}"
            db.update_thread_title(st.session_state['thread_id'], thread_title)
            db.update_thread_info(st.session_state['thread_id'], title, company_name)
            st.session_state['threads'] = db.get_all_threads()
        
        requirements = json.loads(requirements_str)
        with st.spinner("🔨 Creating Job Description and Application Form..."):
            response = requests.post(
                "http://127.0.0.1:8000/api/create_job",
                json={"title": title, "company_name": company_name, "requirements": requirements}
            )

        if response.status_code == 200:
            with st.spinner("📥 Fetching Generated Job Description..."):
                output_response = requests.get(
                    "http://127.0.0.1:8000/api/job_output", params={"title": title}
                )

            if output_response.status_code == 200:
                output_data = output_response.json()
                st.session_state.jd_text = output_data.get("output", "")
                st.session_state.show_instructions = True
                st.session_state.show_count_box = False
                st.session_state.proceed_buttons = False
                st.session_state.show_jd = True
                
                # Save to database
                save_thread_state()
                st.rerun()
            else:
                st.error("❌ Failed to fetch job output.")
        else:
            st.error("❌ Failed to create job.")
    except json.JSONDecodeError:
        st.error("⚠️ Requirements must be valid JSON!")

# ---------------------- IMPROVISE HANDLER ----------------------
if st.session_state.jd_improvise:
    try:
        requirements = json.loads(requirements_str)
        with st.spinner("✨ Improvising Job Description..."):
            response = requests.post(
                "http://127.0.0.1:8000/api/jd_improvise",
                json={"title": title, "company_name": company_name, "requirements": requirements}
            )

        if response.status_code == 200:
            with st.spinner("📥 Fetching Updated Description..."):
                output_response = requests.get(
                    "http://127.0.0.1:8000/api/job_output",
                    params={"title": title}
                )

            if output_response.status_code == 200:
                output_data = output_response.json()
                st.session_state.jd_text = output_data.get("output", "")

                st.session_state.show_instructions = False
                st.session_state.show_count_box = True
                st.session_state.proceed_buttons = False
                st.session_state.show_jd = True
                st.session_state.jd_improvise = False
                
                # Save to database
                save_thread_state()
            else:
                st.error("❌ Failed to fetch job output.")
        else:
            st.error("❌ Failed to improvise job.")

    except json.JSONDecodeError:
        st.error("⚠️ Requirements must be valid JSON!")

# ---------------------- DISPLAY JOB DESCRIPTION ----------------------
if st.session_state.show_jd:
    with title_place.container():
        st.markdown(f"""
            <div class="job-description">
                <h2>💼 Job Title: {title}</h2>
            </div>
        """, unsafe_allow_html=True)
    
    with jd_placeholder.container():
        st.markdown(f"""
            <div class="job-description">
                <h3>📋 Generated Job Description</h3>
                {st.session_state.get("jd_text", "")}
            </div>
        """, unsafe_allow_html=True)

# ---------------------- INSTRUCTIONS ----------------------
if st.session_state.show_instructions:
    with status_instruction.container():
        st.markdown("""
            <div class="instruction-box">
                <h4>📌 Next Steps / Instructions:</h4>
                <ol>
                    <li>Add the file upload content question as <strong>"Upload Your Resume"</strong></li>
                    <li>Link the form responses to Google Sheets</li>
                    <li>Provide access to the service account</li>
                </ol>
            </div>
        """, unsafe_allow_html=True)
        
        col1, col2, col3 = st.columns([2, 1, 2])
        with col2:
            if st.button("✅ Done", key="instructions_done_btn", use_container_width=True):
                st.session_state.show_instructions = False
                st.session_state.show_count_box = True
                status_instruction.empty()
                save_thread_state()
                st.rerun()

# ---------------------- COUNT RESPONSES ----------------------
if st.session_state.show_count_box:
    with count_box_placeholder.container():
        st.markdown("""
            <div class="count-container">
                <h4>📊 Application Response Counter</h4>
            </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns([3, 2])
        
        with col1:
            st.text_area(
                "Total Responses Received",
                value=st.session_state.response_count,
                height=80,
                disabled=True,
                label_visibility="collapsed"
            )
        
        with col2:
            st.markdown('<div class="count-button-wrapper">', unsafe_allow_html=True)
            if st.button("🔢 Count Responses", key="count_responses_btn", use_container_width=True):
                try:
                    with st.spinner("🔍 Counting responses..."):
                        response = requests.post(
                            "http://127.0.0.1:8000/api/count_responses",
                            json={
                                "title": title,
                                "company_name": company_name,
                                "requirements": json.loads(requirements_str)
                            }
                        )

                    if response.status_code == 200:
                        data = response.json()
                        st.session_state.response_count = str(
                            data.get("output", {}).get("response_count", 0)
                        )
                        st.session_state.proceed_buttons = True
                        save_thread_state()
                        st.rerun()
                    else:
                        st.error("❌ Failed to count responses.")
                except Exception as e:
                    st.error(f"⚠️ Error: {str(e)}")
            st.markdown('</div>', unsafe_allow_html=True)

# ---------------------- PROCEED / IMPROVISE BUTTONS ----------------------
if st.session_state.proceed_buttons:
    with button_placeholder.container():
        st.markdown("<br>", unsafe_allow_html=True)
        col1, col2, col3, col4, col5 = st.columns([1, 2, 1, 2, 1])

        with col2:
            if st.button("✨ Improvise Description", key="improvise_btn", use_container_width=True):
                st.session_state.clicked_improvise = True

        with col4:
            if st.button("➡️ Proceed to Evaluation", key="proceed_btn", use_container_width=True):
                st.session_state.clicked_proceed = True

# ---------------------- IMPROVISE TRIGGER ----------------------
if st.session_state.clicked_improvise:
    title_place.empty()
    jd_placeholder.empty()
    count_box_placeholder.empty()
    button_placeholder.empty()

    st.session_state.show_jd = False
    st.session_state.show_instructions = False
    st.session_state.show_count_box = False
    st.session_state.proceed_buttons = False
    st.session_state.clicked_proceed = False
    st.session_state.jd_improvise = True
    st.session_state.clicked_improvise = False

    st.rerun()

# ---------------------- PROCEED TRIGGER ----------------------
if st.session_state.clicked_proceed:
    button_placeholder.empty()

    progress_placeholder = st.empty()
    with progress_placeholder.container():
        st.markdown("""
            <div class="spinner-container">
                <h3 style="color: #B8941E; font-family: 'Playfair Display', serif; margin: 0;">⚙️ Processing Resumes</h3>
                <p style="color: #6B5D4F; margin-top: 0.5rem;">Evaluating candidates and sending email notifications...</p>
            </div>
        """, unsafe_allow_html=True)

    try:
        response = requests.post(
            "http://127.0.0.1:8000/api/proceed",
            json={
                "title": title,
                "company_name": company_name,
                "requirements": json.loads(requirements_str)
            }
        )
    except Exception as e:
        progress_placeholder.empty()
        st.error(f"⚠️ Error: {str(e)}")
        st.session_state.clicked_proceed = False
        st.stop()

    progress_placeholder.empty()

    if response.status_code == 200:
        st.markdown("""
            <div class="success-message">
                <h3>✅ Resume Evaluation Completed Successfully!</h3>
                <p>All candidate resumes have been thoroughly evaluated against the job requirements. Email notifications containing their evaluation results have been sent to all candidates.</p>
            </div>
        """, unsafe_allow_html=True)

        st.session_state.proceed_buttons = False
        st.session_state.clicked_proceed = False
        st.session_state.get_details_state = True
        save_thread_state()
    else:
        st.error("❌ Failed to process resumes.")
        st.session_state.clicked_proceed = False

# ---------------------- FETCH DETAILS BUTTON ----------------------
if st.session_state.get_details_state == True:
    st.markdown("<br><br>", unsafe_allow_html=True)
    
    # Display information card before the button
    st.markdown("""
        <div style="background: linear-gradient(135deg, #E8F5E9 0%, #C8E6C9 100%); 
                    padding: 1.5rem 2rem; 
                    border-radius: 12px; 
                    border: 2px solid #81C784;
                    margin-bottom: 2rem;
                    text-align: center;">
            <h4 style="color: #2E7D32; font-family: 'Playfair Display', serif; margin: 0 0 0.5rem 0; font-size: 1.3rem;">
                📧 Next Step: Schedule Interviews
            </h4>
            <p style="color: #1B5E20; margin: 0; font-size: 1rem; line-height: 1.6;">
                Click the button below to send interview invitations to qualified candidates and retrieve meeting details.
            </p>
        </div>
    """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("📅 Send Interview Invitations & Get Details", key="fetch_details_btn", use_container_width=True):
            st.session_state.get_details_state = "fetching"
            save_thread_state()
            st.rerun()

if st.session_state.get_details_state == "fetching":
    
    progress_placeholder = st.empty()
    with progress_placeholder.container():
        st.markdown("""
            <div class="spinner-container">
                <h3 style="color: #B8941E; font-family: 'Playfair Display', serif; margin: 0;">📧 Sending Invitations</h3>
                <p style="color: #6B5D4F; margin-top: 0.5rem;">Scheduling interviews and fetching meeting details...</p>
            </div>
        """, unsafe_allow_html=True)

    try:
        resp_send = requests.post(
            "http://127.0.0.1:8000/api/send_interview",
            json={
                "title": title,
                "company_name": company_name,
                "requirements": json.loads(requirements_str)
            }
        )

        if resp_send.status_code != 200:
            progress_placeholder.empty()
            st.error("❌ Failed to send interview invites.")
            st.session_state.get_details_state = False
            st.stop()

        details_response = requests.post(
            "http://127.0.0.1:8000/api/get_details",
            json={
                "title": title,
                "company_name": company_name,
                "requirements": json.loads(requirements_str)
            }
        )

    except Exception as e:
        progress_placeholder.empty()
        st.error(f"⚠️ Error: {str(e)}")
        st.session_state.get_details_state = False
        st.stop()

    progress_placeholder.empty()

    if details_response.status_code == 200:
        details_data = details_response.json()

        st.session_state.details_data = {
            "candidates": details_data.get("candidates", []),
            "meeting_details": details_data.get("meeting_details", {})
        }

        st.session_state.get_details_state = "done"
        save_thread_state()
        st.rerun()
    else:
        st.error("❌ Failed to fetch meeting details.")
        st.session_state.get_details_state = False

# ---------------------- SHOW DETAILS AFTER FETCH ----------------------
if st.session_state.get_details_state == "done":
    st.markdown("""
        <div class="details-section">
            <h2>👥 Candidate and Meeting Details</h2>
        </div>
    """, unsafe_allow_html=True)

    details_data = st.session_state.details_data
    candidates = details_data.get("candidates", [])
    meeting = details_data.get("meeting_details", {})

    # Show Candidates in Expander
    with st.expander("👤 View Selected Candidates", expanded=True):
        if candidates:
            for c in candidates:
                st.markdown(f"""
                    <div class="candidate-item">
                        ✓ {c}
                    </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No candidates available.")

    # Show Meeting Details in Expander
    with st.expander("📅 View Meeting Details", expanded=True):
        if meeting:
            st.markdown(f"""
                <div style="background: white; padding: 1.5rem; border-radius: 10px; border: 2px solid #E8D5B7;">
                    <p style="margin: 0.75rem 0;"><strong style="color: #B8941E;">📌 Title:</strong> <span style="color: #2C2416;">{meeting.get('title', 'N/A')}</span></p>
                    <p style="margin: 0.75rem 0;"><strong style="color: #B8941E;">🔗 Meet Link:</strong> <a href="{meeting.get('meet_link', '#')}" target="_blank" style="color: #D4AF37;">{meeting.get('meet_link', 'N/A')}</a></p>
                    <p style="margin: 0.75rem 0;"><strong style="color: #B8941E;">📎 Event Link:</strong> <a href="{meeting.get('event_link', '#')}" target="_blank" style="color: #D4AF37;">{meeting.get('event_link', 'N/A')}</a></p>
                    <p style="margin: 0.75rem 0;"><strong style="color: #B8941E;">🕒 Start Time:</strong> <span style="color: #2C2416;">{meeting.get('start_time', 'N/A')}</span></p>
                    <p style="margin: 0.75rem 0;"><strong style="color: #B8941E;">⏱️ Time Interval:</strong> <span style="color: #2C2416;">{meeting.get('time_interval', 'N/A')}</span></p>
                    <p style="margin: 0.75rem 0;"><strong style="color: #B8941E;">🌍 Time Zone:</strong> <span style="color: #2C2416;">{meeting.get('timeZone', 'N/A')}</span></p>
                </div>
            """, unsafe_allow_html=True)
        else:
            st.info("No meeting details available.")

# ---------------------- FOOTER ----------------------
st.markdown("---")
st.markdown("""
    <div style="text-align: center; color: #6B5D4F; padding: 1.5rem; font-size: 0.9rem;">
        <p>Made with ❤️ for Professional Recruitment | © 2025</p>
    </div>
""", unsafe_allow_html=True)