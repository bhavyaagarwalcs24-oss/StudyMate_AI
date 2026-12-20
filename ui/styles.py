"""Unified high-contrast educational SaaS theme CSS for StudyMate AI."""

CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    :root {
        --sm-bg: #F8FAFC;
        --sm-surface: #FFFFFF;
        --sm-text: #1E293B;
        --sm-text-muted: #475569;
        --sm-primary: #4F46E5;
        --sm-primary-dark: #4338CA;
        --sm-primary-soft: #EEF2FF;
        --sm-secondary: #0D9488;
        --sm-secondary-dark: #0F766E;
        --sm-sidebar-bg: #111827;
        --sm-sidebar-hover: #1F2937;
        --sm-sidebar-text: #F8FAFC;
        --sm-sidebar-muted: #94A3B8;
        --sm-border: #E2E8F0;
        --sm-input-border: #CBD5E1;
    }

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        color-scheme: light;
    }

    /* =====================================================================
       1. APP CANVAS, HEADER & BASE TEXT
       ===================================================================== */
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background-color: var(--sm-bg) !important;
        color: var(--sm-text) !important;
    }

    header[data-testid="stHeader"] {
        background-color: var(--sm-bg) !important;
        color: var(--sm-text) !important;
    }

    header[data-testid="stHeader"] button,
    header[data-testid="stHeader"] svg {
        color: var(--sm-text) !important;
        fill: var(--sm-text) !important;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1220px;
    }

    /* Explicit dark readable text for main content headings & markdown */
    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3,
    [data-testid="stMain"] h4,
    [data-testid="stMain"] h5,
    [data-testid="stMain"] h6 {
        color: var(--sm-text) !important;
        font-weight: 700;
        letter-spacing: -0.015em;
    }

    [data-testid="stMain"] p,
    [data-testid="stMain"] li,
    [data-testid="stMain"] strong,
    [data-testid="stMain"] b,
    [data-testid="stMain"] em,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] {
        color: var(--sm-text);
    }

    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] [data-testid="stCaptionContainer"] p,
    [data-testid="stMain"] small {
        color: var(--sm-text-muted) !important;
    }

    [data-testid="stMain"] a {
        color: var(--sm-primary) !important;
    }

    [data-testid="stMain"] hr {
        border-color: var(--sm-border) !important;
    }

    /* Labels across all main widgets */
    [data-testid="stMain"] [data-testid="stWidgetLabel"],
    [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] span,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] label {
        color: var(--sm-text) !important;
        font-weight: 600 !important;
    }

    /* Bordered containers & forms in main area */
    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: var(--sm-surface);
        border-color: var(--sm-border) !important;
        border-radius: 14px !important;
    }

    [data-testid="stMain"] [data-testid="stForm"] {
        background-color: var(--sm-surface);
        border: 1px solid var(--sm-border) !important;
        border-radius: 14px !important;
        padding: 1.25rem !important;
    }

    /* =====================================================================
       2. DARK NAVY SIDEBAR (#111827)
       ===================================================================== */
    section[data-testid="stSidebar"] {
        background-color: var(--sm-sidebar-bg) !important;
        border-right: 1px solid #1F2937;
    }

    section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        background-color: var(--sm-sidebar-bg) !important;
        color: var(--sm-sidebar-text) !important;
    }

    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3,
    section[data-testid="stSidebar"] h4,
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
        color: var(--sm-sidebar-text) !important;
    }

    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: var(--sm-sidebar-muted) !important;
    }

    section[data-testid="stSidebar"] hr {
        border-color: rgba(255, 255, 255, 0.12) !important;
    }

    /* Sidebar Navigation Radio Header */
    section[data-testid="stSidebar"] .stRadio > label,
    section[data-testid="stSidebar"] .stRadio [data-testid="stWidgetLabel"] p {
        color: var(--sm-sidebar-muted) !important;
        font-size: 0.74rem !important;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 700 !important;
    }

    /* Sidebar Navigation Items */
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label {
        background-color: transparent;
        color: var(--sm-sidebar-text) !important;
        padding: 0.58rem 0.85rem;
        border-radius: 10px;
        margin-bottom: 0.25rem;
        border: 1px solid transparent;
        transition: background-color 0.16s ease, border-color 0.16s ease;
        cursor: pointer;
    }

    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:hover {
        background-color: var(--sm-sidebar-hover) !important;
    }

    /* Selected Sidebar Navigation Item -> Indigo (#4F46E5) */
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:has(input:checked) {
        background-color: var(--sm-primary) !important;
        border-color: #6366F1 !important;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.35);
    }

    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:has(input:checked) p,
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label:has(input:checked) span {
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }

    /* Sidebar Expander */
    section[data-testid="stSidebar"] [data-testid="stExpander"] {
        background-color: #1F2937 !important;
        border: 1px solid rgba(255, 255, 255, 0.14) !important;
        border-radius: 12px !important;
    }

    section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
    section[data-testid="stSidebar"] [data-testid="stExpander"] summary p,
    section[data-testid="stSidebar"] [data-testid="stExpander"] summary svg {
        color: var(--sm-sidebar-text) !important;
        fill: var(--sm-sidebar-text) !important;
    }

    /* Keep inputs inside sidebar profile consistent: white bg, dark text */
    section[data-testid="stSidebar"] .stTextInput input,
    section[data-testid="stSidebar"] .stNumberInput input,
    section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        color: #1E293B !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 8px !important;
    }

    section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] span,
    section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] div,
    section[data-testid="stSidebar"] .stSelectbox [data-baseweb="select"] svg {
        color: #1E293B !important;
        fill: #1E293B !important;
    }

    /* Sidebar Buttons */
    section[data-testid="stSidebar"] .stButton > button,
    section[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] > button {
        background-color: #1F2937 !important;
        color: #F8FAFC !important;
        border: 1px solid #374151 !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        transition: background-color 0.16s ease, border-color 0.16s ease;
    }

    section[data-testid="stSidebar"] .stButton > button p,
    section[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] > button p {
        color: #F8FAFC !important;
    }

    section[data-testid="stSidebar"] .stButton > button:hover,
    section[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] > button:hover {
        background-color: var(--sm-primary) !important;
        border-color: #6366F1 !important;
    }

    /* Brand Header in Sidebar */
    .sm-brand {
        padding: 0.35rem 0.15rem 0.95rem 0.15rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.12);
        margin-bottom: 0.95rem;
    }
    .sm-brand-title {
        font-size: 1.38rem;
        font-weight: 800;
        color: #FFFFFF !important;
        letter-spacing: -0.02em;
        margin: 0;
    }
    .sm-brand-sub {
        font-size: 0.78rem;
        color: #CBD5E1 !important;
        margin-top: 0.18rem;
    }

    /* Authenticated User Chip in Sidebar */
    .sm-user-chip {
        background-color: #1F2937;
        border: 1px solid #374151;
        border-radius: 12px;
        padding: 0.72rem 0.88rem;
        margin-bottom: 0.85rem;
    }
    .sm-user-name {
        font-size: 0.92rem;
        font-weight: 700;
        color: #F8FAFC !important;
        margin: 0;
    }
    .sm-user-email {
        font-size: 0.74rem;
        color: #CBD5E1 !important;
        margin-top: 0.12rem;
        word-break: break-all;
    }

    /* API Status Pills in Sidebar */
    .sm-status-ok {
        background-color: #064E3B;
        border: 1px solid #10B981;
        color: #ECFDF5 !important;
        padding: 0.55rem 0.78rem;
        border-radius: 10px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-bottom: 0.45rem;
    }
    .sm-status-warn {
        background-color: #78350F;
        border: 1px solid #F59E0B;
        color: #FFFBEB !important;
        padding: 0.55rem 0.78rem;
        border-radius: 10px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-bottom: 0.45rem;
    }
    .sm-status-err {
        background-color: #7F1D1D;
        border: 1px solid #EF4444;
        color: #FEF2F2 !important;
        padding: 0.55rem 0.78rem;
        border-radius: 10px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-bottom: 0.45rem;
    }

    /* Sidebar Alerts */
    section[data-testid="stSidebar"] [data-testid="stAlert"] {
        border-radius: 10px !important;
    }
    section[data-testid="stSidebar"] [data-testid="stAlert"] p {
        color: #1E293B !important;
    }

    /* =====================================================================
       3. INPUT FIELDS, DROPDOWNS, RADIOS, CHECKBOXES, SLIDERS
       ===================================================================== */
    [data-testid="stMain"] .stTextInput input,
    [data-testid="stMain"] .stTextArea textarea,
    [data-testid="stMain"] .stNumberInput input,
    [data-testid="stMain"] .stDateInput input,
    [data-testid="stMain"] [data-baseweb="input"],
    [data-testid="stMain"] [data-baseweb="base-input"],
    [data-testid="stMain"] [data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        color: #1E293B !important;
        border-color: var(--sm-input-border) !important;
        border-radius: 10px !important;
    }

    [data-testid="stMain"] .stTextInput input:focus,
    [data-testid="stMain"] .stTextArea textarea:focus,
    [data-testid="stMain"] .stNumberInput input:focus,
    [data-testid="stMain"] .stDateInput input:focus {
        border-color: var(--sm-primary) !important;
        box-shadow: 0 0 0 2px rgba(79, 70, 229, 0.16) !important;
        outline: none !important;
    }

    [data-testid="stMain"] input::placeholder,
    [data-testid="stMain"] textarea::placeholder {
        color: #64748B !important;
        opacity: 1 !important;
    }

    /* Selectbox value text & chevron */
    [data-testid="stMain"] [data-baseweb="select"] span,
    [data-testid="stMain"] [data-baseweb="select"] div,
    [data-testid="stMain"] [data-baseweb="select"] svg {
        color: #1E293B !important;
        fill: #1E293B !important;
    }

    /* Dropdown popover menus (mounted in body root) */
    [data-baseweb="popover"],
    [data-baseweb="popover"] ul,
    [data-baseweb="popover"] [role="listbox"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--sm-border) !important;
        border-radius: 10px !important;
        box-shadow: 0 10px 26px rgba(15, 23, 42, 0.12) !important;
    }

    [data-baseweb="popover"] li,
    [data-baseweb="popover"] [role="option"] {
        background-color: #FFFFFF !important;
        color: #1E293B !important;
    }

    [data-baseweb="popover"] li:hover,
    [data-baseweb="popover"] [role="option"]:hover,
    [data-baseweb="popover"] [aria-selected="true"] {
        background-color: var(--sm-primary-soft) !important;
        color: #312E81 !important;
    }

    /* Number input +/- buttons */
    [data-testid="stNumberInput"] button {
        background-color: #F1F5F9 !important;
        color: #1E293B !important;
        border-color: var(--sm-input-border) !important;
    }
    [data-testid="stNumberInput"] button svg {
        fill: #1E293B !important;
    }

    /* Main radio & checkbox labels */
    [data-testid="stMain"] .stRadio div[role="radiogroup"] label,
    [data-testid="stMain"] .stRadio div[role="radiogroup"] label p,
    [data-testid="stMain"] .stRadio div[role="radiogroup"] label span,
    [data-testid="stMain"] .stCheckbox label,
    [data-testid="stMain"] .stCheckbox label p,
    [data-testid="stMain"] .stCheckbox label span {
        color: var(--sm-text) !important;
    }

    /* Slider labels & values */
    [data-testid="stMain"] [data-testid="stSlider"] label,
    [data-testid="stMain"] [data-testid="stSlider"] p,
    [data-testid="stMain"] [data-testid="stSlider"] div[data-testid="stTickBarMin"],
    [data-testid="stMain"] [data-testid="stSlider"] div[data-testid="stTickBarMax"],
    [data-testid="stMain"] [data-testid="stThumbValue"] {
        color: var(--sm-text) !important;
        font-weight: 600;
    }

    /* File Uploader */
    [data-testid="stMain"] [data-testid="stFileUploader"] section {
        background-color: #FFFFFF !important;
        border: 2px dashed var(--sm-input-border) !important;
        border-radius: 12px !important;
        color: var(--sm-text) !important;
    }
    [data-testid="stMain"] [data-testid="stFileUploader"] section span,
    [data-testid="stMain"] [data-testid="stFileUploader"] section small,
    [data-testid="stMain"] [data-testid="stFileUploader"] section div {
        color: var(--sm-text-muted) !important;
    }
    [data-testid="stMain"] [data-testid="stFileUploader"] section button {
        background-color: var(--sm-primary-soft) !important;
        color: var(--sm-primary) !important;
        border: 1px solid #C7D2FE !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
    }

    /* Chat Input & Chat Messages */
    [data-testid="stChatMessage"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--sm-border) !important;
        border-radius: 14px !important;
        padding: 0.9rem 1.05rem !important;
        margin-bottom: 0.65rem !important;
    }
    [data-testid="stChatMessage"] p,
    [data-testid="stChatMessage"] li,
    [data-testid="stChatMessage"] strong,
    [data-testid="stChatMessage"] span {
        color: var(--sm-text) !important;
    }

    [data-testid="stChatInput"] {
        background-color: var(--sm-bg) !important;
    }
    [data-testid="stChatInput"] textarea {
        background-color: #FFFFFF !important;
        color: #1E293B !important;
        border: 1px solid var(--sm-input-border) !important;
        border-radius: 12px !important;
    }

    /* =====================================================================
       4. TABS, EXPANDERS, METRICS & ALERTS
       ===================================================================== */
    [data-testid="stMain"] .stTabs [data-baseweb="tab-list"] {
        gap: 0.35rem;
        border-bottom: 2px solid var(--sm-border);
    }

    [data-testid="stMain"] .stTabs button[role="tab"] {
        background-color: transparent !important;
        color: var(--sm-text-muted) !important;
        font-weight: 600 !important;
        padding: 0.65rem 1rem !important;
        border-radius: 8px 8px 0 0 !important;
    }

    [data-testid="stMain"] .stTabs button[role="tab"] p {
        color: var(--sm-text-muted) !important;
        font-weight: 600 !important;
    }

    [data-testid="stMain"] .stTabs button[role="tab"]:hover p {
        color: var(--sm-primary) !important;
    }

    [data-testid="stMain"] .stTabs button[role="tab"][aria-selected="true"] {
        background-color: var(--sm-primary-soft) !important;
    }

    [data-testid="stMain"] .stTabs button[role="tab"][aria-selected="true"] p {
        color: var(--sm-primary) !important;
        font-weight: 700 !important;
    }

    [data-testid="stMain"] .stTabs [data-baseweb="tab-highlight"] {
        background-color: var(--sm-primary) !important;
    }

    /* Expanders in main area */
    [data-testid="stMain"] [data-testid="stExpander"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--sm-border) !important;
        border-radius: 12px !important;
    }
    [data-testid="stMain"] [data-testid="stExpander"] summary,
    [data-testid="stMain"] [data-testid="stExpander"] summary p,
    [data-testid="stMain"] [data-testid="stExpander"] summary span,
    [data-testid="stMain"] [data-testid="stExpander"] summary svg {
        color: var(--sm-text) !important;
        fill: var(--sm-text) !important;
        font-weight: 600 !important;
    }

    /* Native st.metric */
    [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid var(--sm-border);
        border-radius: 12px;
        padding: 0.85rem 1rem;
    }
    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] p {
        color: var(--sm-text-muted) !important;
        font-weight: 600 !important;
    }
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] div {
        color: var(--sm-text) !important;
        font-weight: 800 !important;
    }

    /* Alerts: Success / Info / Warning / Error */
    [data-testid="stAlert"] {
        border-radius: 12px !important;
    }
    [data-testid="stAlertContentSuccess"] {
        background-color: #F0FDF4 !important;
        color: #14532D !important;
    }
    [data-testid="stAlertContentSuccess"] p,
    [data-testid="stAlertContentSuccess"] strong,
    [data-testid="stAlertContentSuccess"] li {
        color: #14532D !important;
    }
    [data-testid="stAlertContentInfo"] {
        background-color: #EFF6FF !important;
        color: #1E3A8A !important;
    }
    [data-testid="stAlertContentInfo"] p,
    [data-testid="stAlertContentInfo"] strong,
    [data-testid="stAlertContentInfo"] li {
        color: #1E3A8A !important;
    }
    [data-testid="stAlertContentWarning"] {
        background-color: #FFFBEB !important;
        color: #78350F !important;
    }
    [data-testid="stAlertContentWarning"] p,
    [data-testid="stAlertContentWarning"] strong,
    [data-testid="stAlertContentWarning"] li {
        color: #78350F !important;
    }
    [data-testid="stAlertContentError"] {
        background-color: #FEF2F2 !important;
        color: #7F1D1D !important;
    }
    [data-testid="stAlertContentError"] p,
    [data-testid="stAlertContentError"] strong,
    [data-testid="stAlertContentError"] li {
        color: #7F1D1D !important;
    }

    /* Code blocks */
    [data-testid="stMain"] pre,
    [data-testid="stMain"] code {
        background-color: #F1F5F9 !important;
        color: #0F172A !important;
    }

    /* Progress bar label */
    [data-testid="stProgress"] p {
        color: var(--sm-text) !important;
        font-weight: 600 !important;
    }

    /* =====================================================================
       5. BUTTONS (Primary Indigo, Secondary White, Download Teal)
       ===================================================================== */
    [data-testid="stMain"] div.stButton > button,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button {
        border-radius: 10px !important;
        font-weight: 600 !important;
        padding: 0.5rem 1.05rem !important;
        transition: all 0.16s ease !important;
    }

    /* Primary Button: Indigo + White Text */
    [data-testid="stMain"] div.stButton > button[kind="primary"],
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="primary"] {
        background-color: var(--sm-primary) !important;
        border: 1px solid var(--sm-primary) !important;
        color: #FFFFFF !important;
    }
    [data-testid="stMain"] div.stButton > button[kind="primary"] p,
    [data-testid="stMain"] div.stButton > button[kind="primary"] span,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="primary"] p,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="primary"] span {
        color: #FFFFFF !important;
    }
    [data-testid="stMain"] div.stButton > button[kind="primary"]:hover,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
        background-color: var(--sm-primary-dark) !important;
        border-color: var(--sm-primary-dark) !important;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.28) !important;
    }

    /* Secondary Button: White + Dark Text */
    [data-testid="stMain"] div.stButton > button[kind="secondary"],
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="secondary"] {
        background-color: #FFFFFF !important;
        border: 1px solid var(--sm-input-border) !important;
        color: var(--sm-text) !important;
    }
    [data-testid="stMain"] div.stButton > button[kind="secondary"] p,
    [data-testid="stMain"] div.stButton > button[kind="secondary"] span,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="secondary"] p,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="secondary"] span {
        color: var(--sm-text) !important;
    }
    [data-testid="stMain"] div.stButton > button[kind="secondary"]:hover,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="secondary"]:hover {
        background-color: var(--sm-primary-soft) !important;
        border-color: var(--sm-primary) !important;
    }
    [data-testid="stMain"] div.stButton > button[kind="secondary"]:hover p,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button[kind="secondary"]:hover p {
        color: var(--sm-primary) !important;
    }

    /* Download / Export Buttons: Teal + White Text */
    [data-testid="stMain"] div.stDownloadButton > button {
        background-color: var(--sm-secondary) !important;
        border: 1px solid var(--sm-secondary) !important;
        color: #FFFFFF !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
    }
    [data-testid="stMain"] div.stDownloadButton > button p,
    [data-testid="stMain"] div.stDownloadButton > button span {
        color: #FFFFFF !important;
    }
    [data-testid="stMain"] div.stDownloadButton > button:hover {
        background-color: var(--sm-secondary-dark) !important;
        border-color: var(--sm-secondary-dark) !important;
    }

    /* =====================================================================
       6. CUSTOM BRANDED CARDS, HERO, BADGES & REVIEWS
       ===================================================================== */
    .sm-hero {
        background: linear-gradient(135deg, #312E81 0%, #4F46E5 55%, #0D9488 100%);
        color: #FFFFFF !important;
        padding: 1.9rem 2.1rem;
        border-radius: 18px;
        margin-bottom: 1.4rem;
        box-shadow: 0 12px 28px rgba(49, 46, 129, 0.16);
    }
    .sm-hero h1 {
        color: #FFFFFF !important;
        font-size: 1.92rem;
        font-weight: 800;
        margin: 0 0 0.45rem 0;
        letter-spacing: -0.02em;
    }
    .sm-hero p {
        color: #E0E7FF !important;
        font-size: 1rem;
        margin: 0;
        max-width: 720px;
        line-height: 1.55;
    }
    .sm-hero-pill {
        display: inline-block;
        background: rgba(255, 255, 255, 0.2);
        color: #FFFFFF !important;
        padding: 0.25rem 0.78rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        margin-bottom: 0.7rem;
        letter-spacing: 0.04em;
    }

    .sm-kpi {
        background: #FFFFFF;
        border: 1px solid var(--sm-border);
        border-radius: 14px;
        padding: 1.15rem 1.25rem;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.9rem;
    }
    .sm-kpi-label {
        font-size: 0.78rem;
        font-weight: 700;
        color: var(--sm-text-muted) !important;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .sm-kpi-val {
        font-size: 1.78rem;
        font-weight: 800;
        color: var(--sm-text) !important;
        margin: 0.22rem 0 0.12rem 0;
        line-height: 1.2;
    }
    .sm-kpi-sub {
        font-size: 0.8rem;
        color: var(--sm-secondary) !important;
        font-weight: 600;
    }

    .sm-card {
        background: #FFFFFF;
        border: 1px solid var(--sm-border);
        border-radius: 15px;
        padding: 1.3rem 1.35rem;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        height: 100%;
        min-height: 152px;
        margin-bottom: 0.55rem;
        border-top: 4px solid var(--sm-primary);
    }
    .sm-card.teal { border-top-color: var(--sm-secondary); }
    .sm-card.amber { border-top-color: #D97706; }
    .sm-card.rose { border-top-color: #E11D48; }
    .sm-card-icon {
        font-size: 1.55rem;
        margin-bottom: 0.45rem;
    }
    .sm-card-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: var(--sm-text) !important;
        margin-bottom: 0.35rem;
    }
    .sm-card-desc {
        font-size: 0.88rem;
        color: var(--sm-text-muted) !important;
        line-height: 1.48;
    }

    .sm-panel {
        background: #FFFFFF;
        border: 1px solid var(--sm-border);
        border-radius: 14px;
        padding: 1.15rem 1.3rem;
        color: var(--sm-text) !important;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
        margin-bottom: 0.9rem;
    }
    .sm-panel strong {
        color: var(--sm-text) !important;
    }

    .sm-agent-badge {
        display: inline-block;
        background: #EEF2FF;
        color: #3730A3 !important;
        border: 1px solid #C7D2FE;
        font-size: 0.72rem;
        font-weight: 600;
        padding: 0.18rem 0.58rem;
        border-radius: 999px;
        margin-top: 0.35rem;
        margin-right: 0.35rem;
    }
    .sm-tool-badge {
        display: inline-block;
        background: #CCFBF1;
        color: #115E59 !important;
        border: 1px solid #99F6E4;
        font-size: 0.71rem;
        font-weight: 600;
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        margin-top: 0.35rem;
        margin-right: 0.3rem;
    }

    .sm-topic-pill {
        display: inline-block;
        background: #EEF2FF;
        color: #312E81 !important;
        border: 1px solid #C7D2FE;
        border-radius: 999px;
        padding: 0.28rem 0.75rem;
        font-size: 0.82rem;
        font-weight: 600;
        margin: 0.2rem 0.3rem 0.2rem 0;
    }

    .sm-review-ok {
        background: #F0FDF4;
        border: 1px solid #BBF7D0;
        border-left: 4px solid #16A34A;
        color: #14532D !important;
        padding: 0.9rem 1.05rem;
        border-radius: 10px;
        margin-bottom: 0.75rem;
    }
    .sm-review-ok strong, .sm-review-ok b, .sm-review-ok span {
        color: #14532D !important;
    }
    .sm-review-bad {
        background: #FEF2F2;
        border: 1px solid #FECACA;
        border-left: 4px solid #DC2626;
        color: #7F1D1D !important;
        padding: 0.9rem 1.05rem;
        border-radius: 10px;
        margin-bottom: 0.75rem;
    }
    .sm-review-bad strong, .sm-review-bad b, .sm-review-bad span {
        color: #7F1D1D !important;
    }

    .sm-prio-high {
        background: #FEE2E2; color: #991B1B !important;
        padding: 0.16rem 0.52rem; border-radius: 6px; font-size: 0.72rem; font-weight: 700;
    }
    .sm-prio-med {
        background: #FEF3C7; color: #92400E !important;
        padding: 0.16rem 0.52rem; border-radius: 6px; font-size: 0.72rem; font-weight: 700;
    }
    .sm-prio-low {
        background: #E0F2FE; color: #075985 !important;
        padding: 0.16rem 0.52rem; border-radius: 6px; font-size: 0.72rem; font-weight: 700;
    }

    /* =====================================================================
       7. AUTHENTICATION / LOGIN / SIGNUP SCREEN
       ===================================================================== */
    .sm-auth-brand-panel {
        background: linear-gradient(145deg, #1E1B4B 0%, #3730A3 48%, #0F766E 100%);
        color: #FFFFFF !important;
        border-radius: 22px;
        padding: 2.4rem 2.2rem;
        box-shadow: 0 18px 42px rgba(49, 46, 129, 0.2);
        min-height: 490px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .sm-auth-logo {
        display: inline-flex;
        align-items: center;
        gap: 0.7rem;
        margin-bottom: 1.35rem;
    }
    .sm-auth-logo-mark {
        width: 48px;
        height: 48px;
        border-radius: 14px;
        background: rgba(255, 255, 255, 0.18);
        border: 1px solid rgba(255, 255, 255, 0.3);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1.55rem;
    }
    .sm-auth-logo-text {
        font-size: 1.65rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #FFFFFF !important;
    }
    .sm-auth-tagline {
        font-size: 1.95rem;
        font-weight: 800;
        line-height: 1.2;
        letter-spacing: -0.025em;
        color: #FFFFFF !important;
        margin: 0 0 0.85rem 0;
    }
    .sm-auth-sub {
        font-size: 0.96rem;
        line-height: 1.6;
        color: #E0E7FF !important;
        margin-bottom: 1.5rem;
    }
    .sm-auth-feature {
        display: flex;
        align-items: flex-start;
        gap: 0.7rem;
        background: rgba(255, 255, 255, 0.12);
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 12px;
        padding: 0.78rem 0.95rem;
        margin-bottom: 0.65rem;
        font-size: 0.88rem;
        color: #F8FAFC !important;
    }
    .sm-auth-feature strong {
        color: #FFFFFF !important;
    }
    .sm-auth-foot {
        font-size: 0.78rem;
        color: #E2E8F0 !important;
        border-top: 1px solid rgba(255, 255, 255, 0.18);
        padding-top: 0.95rem;
        margin-top: 1.1rem;
    }
    .sm-auth-card-header {
        margin-bottom: 1rem;
    }
    .sm-auth-card-title {
        font-size: 1.55rem;
        font-weight: 800;
        color: var(--sm-text) !important;
        margin: 0 0 0.2rem 0;
        letter-spacing: -0.02em;
    }
    .sm-auth-card-desc {
        font-size: 0.9rem;
        color: var(--sm-text-muted) !important;
        margin: 0;
    }

    /* =====================================================================
       8. RESPONSIVE POLISH
       ===================================================================== */
    @media (max-width: 900px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }
        .sm-hero {
            padding: 1.35rem 1.4rem;
        }
        .sm-hero h1 {
            font-size: 1.5rem;
        }
        .sm-auth-brand-panel {
            min-height: auto;
            padding: 1.7rem 1.5rem;
            margin-bottom: 1rem;
        }
        .sm-auth-tagline {
            font-size: 1.5rem;
        }
    }
</style>
"""
