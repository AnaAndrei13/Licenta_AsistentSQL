
CSS = """

<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=DM+Sans:wght@300;400;500;600&display=swap');

.block-container {
    padding-top: 2rem !important;
}

*, html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

/* Chat messages */
.msg-user {
    display: flex;
    justify-content: flex-end;
    margin: 0.75rem 0;
}

.msg-user .bubble {
    background: #9b9bb8;
    color:  #ffffff;
    padding: 0.75rem 1.1rem;
    border-radius: 18px 18px 4px 18px;
    max-width: 75%;
    font-size: 15px;
    line-height: 1.5;
}

.msg-bot {
    display: flex;
    justify-content: flex-start;
    margin: 0.75rem 0;
    gap: 10px;
    align-items: flex-start;
}

.msg-bot .avatar {
    width: 32px;
    height: 32px;
    background: linear-gradient(135deg, #3b82f6, #8b5cf6);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    flex-shrink: 0;
    margin-top: 2px;
}

.msg-bot .bubble {
    background: #ccdede;   
    border-radius: 18px 18px 4px 18px;
    color: #9b9bb8;
    padding: 0.75rem 1.1rem;
    border-radius: 4px 18px 18px 18px;
    max-width: 75%;
    font-size: 14px;
    line-height: 1.5;
}

.sql-block {
    background: #eef4f4;
    border: 1px solid #b8d0d0;
    border-left: 3px solid #3b82f6;
    border-radius: 6px;
    color: #0f5a3a;
    font-family: 'JetBrains Mono', monospace;
    font-size: 13px;
    white-space: pre-wrap;
    margin-top: 0.5rem;
    overflow-x: auto;
    padding: 0.85rem 1rem;
}

.timestamp {
    font-size: 10px;
    color: #555570;
    margin-top: 4px;
    text-align: right;
}


/* Chat input area */
.chat-input-area {
    position: sticky;
    bottom: 0;
    background: #0c0c10;
    padding: 1rem 0;
    border-top: 1px solid #1e1e2e;
}

/* Schema tabs */
.stTabs [data-baseweb="tab-list"] {
    background: #b2b2c2;
    border-radius: 8px;
    padding: 4px;
    gap: 8px;
}

.stTabs [data-baseweb="tab"] {
    background: transparent;
    color: #fffff !important;
    border-radius: 6px;
    font-family: 'DM Sans', sans-serif;
    font-weight: 500;
    font-size: 13px;
}
.stTabs [aria-selected="true"] {
    background: transparent;
    color: #4e4e61 !important;
}
.stTabs [data-baseweb="tab"]:hover {
    background: #00000 !important;
    color: #6f6fb0 !important;
    border-bottom: none !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background: transparent !important;
    display: none !important;
}



.stTabs [data-baseweb="tab-border"] {
    display: none !important;
}
/* Inputs */
.stTextInput > div > div,
.stTextArea > div > div {
    background: #e6e6ed !important;
    border-radius: 12px !important;
    border: 1px solid #3b4660 !important;
}
.stTextInput > div,
.stTextArea > div {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}
.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    background: transparent !important;
    border: none !important;
    color: #3a3f4f !important;
    border-radius: 12px !important;
    padding: 0.7rem 1rem !important;
    box-shadow: none !important;
}

.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    outline: none !important;
    box-shadow: none !important;
}

.stTextArea > div > div > textarea {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 13px !important;
}
/* Buttons */
.stButton > button {
    background: #aaaac2 !important;
    color: white !important;
    border: none !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 600 !important;
    border-radius: 8px !important;
    padding: 0.5rem 1.5rem !important;
    transition: all 0.2s !important;
}
.stButton > button:hover {
    background: #9b9bc2 !important;
    transform: translateY(-1px) !important;
}

/*    Sidebar    */
div[data-testid="stSidebar"] {
    background: #c8c8d8;
    border-right: 1px solid #1e1e2e;
}

/* File uploader */
.stFileUploader > div {
    background: #c8c8d8 !important;
    border: 1px dashed #2a2a38 !important;
    border-radius: 8px !important;
}

/* Schema badge */
.schema-badge {
    display: inline-block;
    background: #1e2d1e;
    border: 1px solid #2d4a2d;
    color: #7dd3a8;
    font-size: 11px;
    font-family: 'JetBrains Mono', monospace;
    padding: 2px 8px;
    border-radius: 4px;
    margin: 2px;
}

.empty-state {
    text-align: center;
    padding: 4rem 2rem;
    color: #3a3a55;
}
.empty-state h2 {
    font-size: 2rem;
    font-weight: 300;
    color: #4a4a6a;
    margin-bottom: 0.5rem;
}
.empty-state p {
    font-size: 14px;
    color: #3a3a55;
}



</style>

"""



