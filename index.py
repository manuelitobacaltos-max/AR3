"""
Vienovo Philippines — AR Statement Portal v1.0 (Python/Streamlit)
=================================================================
Login → Customer Search → SOA View → Auto-email with PDF attachment
"""

import streamlit as st
import streamlit_authenticator as stauth
import pandas as pd
import plotly.graph_objects as go
import yaml
from yaml.loader import SafeLoader
from datetime import date, datetime
import io
import os
from dotenv import load_dotenv

from modules.database import get_all_ar_data, get_customer_soa
from modules.pdf_generator import generate_soa_pdf
from modules.email_sender import send_soa_email

load_dotenv()

# ── Page config ──────────────────────────────────────────────
st.set_page_config(
    page_title="Vienovo AR Portal",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ── Custom CSS ───────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;800&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }

.main-header {
    background: linear-gradient(135deg, #0B1929 0%, #132540 50%, #0a3d6b 100%);
    padding: 16px 32px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: -1rem -1rem 1.5rem -1rem;
    border-bottom: 2px solid #78BE20;
}
.header-brand { color: white; font-size: 13px; font-weight: 800; letter-spacing: .05em; }
.header-sub { color: rgba(255,255,255,.5); font-size: 10px; margin-top: 2px; }
.live-badge {
    background: rgba(120,190,32,.15); border: 1px solid rgba(120,190,32,.3);
    border-radius: 20px; padding: 4px 12px; color: #78BE20;
    font-size: 11px; font-weight: 700;
}

.soa-card {
    background: linear-gradient(135deg, #0B1929 0%, #132540 100%);
    border-radius: 14px; padding: 24px 28px; color: white;
    margin-bottom: 16px;
}
.soa-card h2 { font-size: 22px; font-weight: 800; margin: 10px 0; }
.soa-meta { font-size: 11px; color: rgba(255,255,255,.6); }
.code-tag {
    background: rgba(255,255,255,.1); border: 1px solid rgba(255,255,255,.2);
    border-radius: 6px; padding: 2px 10px; font-size: 11px; display: inline-block;
}

.metric-card {
    background: white; border: 1px solid #e2e8f0;
    border-radius: 14px; padding: 20px 24px;
    box-shadow: 0 2px 12px rgba(15,29,46,.07);
}
.metric-label { font-size: 10px; font-weight: 700; color: #94a3b8;
                letter-spacing: .14em; text-transform: uppercase; margin-bottom: 8px; }
.metric-value { font-size: 26px; font-weight: 900; color: #0B1929; }
.metric-sub { font-size: 11px; color: #64748b; margin-top: 4px; }
.metric-overdue .metric-value { color: #dc2626; }
.metric-current .metric-value { color: #15803d; }

.section-card {
    background: white; border: 1px solid #e2e8f0;
    border-radius: 14px; margin-bottom: 16px;
    box-shadow: 0 2px 12px rgba(15,29,46,.07);
    overflow: hidden;
}
.section-header {
    padding: 14px 20px; border-bottom: 1px solid #e2e8f0;
    font-size: 10px; font-weight: 700; color: #94a3b8;
    letter-spacing: .16em; text-transform: uppercase;
}

.inv-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.inv-table th {
    padding: 10px 14px; text-align: left; font-size: 10px; font-weight: 700;
    color: #94a3b8; letter-spacing: .1em; text-transform: uppercase;
    border-bottom: 1px solid #e2e8f0; background: #f8fafc;
}
.inv-table td { padding: 10px 14px; border-bottom: 1px solid #f1f5f9; }
.inv-table tr:hover td { background: #f8fafc; }
.badge-overdue { background: #fee2e2; color: #b91c1c; padding: 2px 8px;
                 border-radius: 99px; font-size: 10px; font-weight: 700; }
.badge-current { background: #dcfce7; color: #15803d; padding: 2px 8px;
                 border-radius: 99px; font-size: 10px; font-weight: 700; }

.send-btn {
    background: #78BE20 !important; color: white !important;
    border: none !important; border-radius: 10px !important;
    font-weight: 700 !important; font-size: 14px !important;
    padding: 12px 28px !important;
}
.login-wrap { max-width: 420px; margin: 80px auto; }

.stButton > button {
    border-radius: 10px !important; font-weight: 600 !important;
}
</style>
""", unsafe_allow_html=True)

# ── Auth setup ───────────────────────────────────────────────
def load_auth_config():
    config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    with open(config_path) as f:
        return yaml.load(f, Loader=SafeLoader)

config = load_auth_config()
authenticator = stauth.Authenticate(
    config["credentials"],
    config["cookie"]["name"],
    config["cookie"]["key"],
    config["cookie"]["expiry_days"],
)

# ── Helper functions ─────────────────────────────────────────
def php(amount):
    try:
        return f"{float(amount):,.2f}"
    except:
        return "0.00"

def calc_aging(df: pd.DataFrame) -> dict:
    ag = {
        "current": df.loc[df["DaysDue"] <= 0, "BalanceDue"].sum(),
        "d1":      df.loc[(df["DaysDue"] > 0)  & (df["DaysDue"] <= 30),  "BalanceDue"].sum(),
        "d31":     df.loc[(df["DaysDue"] > 30) & (df["DaysDue"] <= 60),  "BalanceDue"].sum(),
        "d61":     df.loc[(df["DaysDue"] > 60) & (df["DaysDue"] <= 90),  "BalanceDue"].sum(),
        "d91":     df.loc[(df["DaysDue"] > 90) & (df["DaysDue"] <= 120), "BalanceDue"].sum(),
        "over":    df.loc[df["DaysDue"] > 120,  "BalanceDue"].sum(),
    }
    ag["overdue"] = ag["d1"] + ag["d31"] + ag["d61"] + ag["d91"] + ag["over"]
    ag["total"]   = ag["current"] + ag["overdue"]
    return ag

def render_aging_chart(ag: dict):
    labels = ["Current", "1-30d", "31-60d", "61-90d", "91-120d", ">120d"]
    values = [ag["current"], ag["d1"], ag["d31"], ag["d61"], ag["d91"], ag["over"]]
    colors = ["#78BE20", "#f59e0b", "#f97316", "#ef4444", "#dc2626", "#991b1b"]

    fig = go.Figure(go.Bar(
        x=labels, y=values,
        marker_color=[c if v > 0 else "#e2e8f0" for v, c in zip(values, colors)],
        text=[f"PHP {php(v)}" if v > 0 else "" for v in values],
        textposition="outside",
        hovertemplate="%{x}: PHP %{y:,.2f}<extra></extra>",
    ))
    fig.update_layout(
        height=220, margin=dict(l=0, r=0, t=10, b=0),
        plot_bgcolor="white", paper_bgcolor="white",
        yaxis=dict(showgrid=True, gridcolor="#f1f5f9", showticklabels=False),
        xaxis=dict(showgrid=False),
        showlegend=False, font=dict(family="Inter", size=11),
    )
    return fig

def render_invoice_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "<p style='color:#94a3b8;text-align:center;padding:20px;'>No invoices</p>"
    rows = ""
    for _, r in df.iterrows():
        od = r["DaysDue"] > 0 if pd.notna(r["DaysDue"]) else False
        badge = (f'<span class="badge-overdue">OVERDUE</span>' if od
                 else f'<span class="badge-current">CURRENT</span>')
        days_color = "color:#dc2626;font-weight:700;" if od else ""
        rows += f"""<tr>
            <td>{r.get('DocDate','')}</td>
            <td>{r.get('DocDueDate','')}</td>
            <td>{r.get('DocNum','')}</td>
            <td>{r.get('NumAtCard','') or '—'}</td>
            <td style="text-align:right;{days_color}">{int(r['DaysDue']) if pd.notna(r['DaysDue']) else '—'}</td>
            <td style="text-align:right;">PHP {php(r.get('DocTotal',0))}</td>
            <td style="text-align:right;">PHP {php(r.get('PaidToDate',0))}</td>
            <td style="text-align:right;font-weight:700;">PHP {php(r.get('BalanceDue',0))}</td>
            <td>{badge}</td>
        </tr>"""
    return f"""<table class="inv-table">
        <thead><tr>
            <th>INV DATE</th><th>DUE DATE</th><th>SI NO.</th><th>DR#</th>
            <th style="text-align:right">DAYS OD</th>
            <th style="text-align:right">TOTAL</th>
            <th style="text-align:right">PAID</th>
            <th style="text-align:right">BALANCE</th>
            <th>STATUS</th>
        </tr></thead>
        <tbody>{rows}</tbody>
    </table>"""

# ══════════════════════════════════════════════════════════════
#  MAIN APP
# ══════════════════════════════════════════════════════════════
def main():
    # ── Header ──────────────────────────────────────────────
    st.markdown("""
    <div class="main-header">
        <div>
            <div class="header-brand">AR STATEMENT PORTAL</div>
            <div class="header-sub">Credit &amp; Collection · Vienovo Philippines, Inc.</div>
        </div>
        <div class="live-badge">● LIVE SAP</div>
    </div>
    """, unsafe_allow_html=True)

    # ── Load all AR data (cached 15 min) ─────────────────────
    @st.cache_data(ttl=900, show_spinner="Loading SAP data...")
    def load_data():
        return get_all_ar_data()

    with st.spinner("Connecting to SAP database..."):
        try:
            ar_df = load_data()
            if ar_df.empty:
                st.error("Cannot connect to SAP database. Check VPN/network.")
                st.stop()
        except Exception as e:
            st.error(f"Database error: {e}")
            st.stop()

    # Customer summary
    customers = (
        ar_df.groupby("CardCode")
        .agg(CardName=("CardName","first"), TotalDue=("BalanceDue","sum"),
             InvCount=("DocNum","count"), Email=("Email","first"))
        .reset_index()
        .sort_values("CardName")
    )

    # ── Customer search ──────────────────────────────────────
    col_hdr, col_stat = st.columns([3, 1])
    with col_hdr:
        st.markdown("### Statement of Account")
        st.markdown(f"<span style='color:#64748b;font-size:13px;'>Search a customer to view open invoices and send collection email.</span>", unsafe_allow_html=True)
    with col_stat:
        st.metric("Customers", len(customers))
        st.metric("Total Invoices", len(ar_df))

    options = {f"{r.CardName}  ({r.CardCode})": r.CardCode for _, r in customers.iterrows()}
    choice = st.selectbox(
        "🔍 Search Customer",
        options=["— Select a customer —"] + list(options.keys()),
        key="customer_select"
    )

    if choice == "— Select a customer —":
        st.info("Select a customer above to view their Statement of Account.")
        return

    selected_code = options[choice]
    cust_row = customers[customers["CardCode"] == selected_code].iloc[0]
    cust_df  = ar_df[ar_df["CardCode"] == selected_code].copy()
    ag = calc_aging(cust_df)

    # ── Customer card ────────────────────────────────────────
    email_info = cust_row.Email if pd.notna(cust_row.Email) and cust_row.Email else "no email on file"
    st.markdown(f"""
    <div class="soa-card">
        <div style="font-size:10px;font-weight:700;color:rgba(255,255,255,.45);letter-spacing:.18em;margin-bottom:8px;">
            CUSTOMER · STATEMENT OF ACCOUNT
        </div>
        <h2>{cust_row.CardName}</h2>
        <div class="soa-meta">
            <span class="code-tag">{selected_code}</span>&nbsp;&nbsp;
            {email_info}&nbsp;&nbsp;·&nbsp;&nbsp;
            as of {date.today().strftime('%Y-%m-%d')}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── 3 Summary cards ──────────────────────────────────────
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-label">TOTAL OPEN</div>
            <div class="metric-value">PHP {php(ag['total'])}</div>
            <div class="metric-sub">{cust_row.InvCount} invoice(s)</div>
        </div>""", unsafe_allow_html=True)
    with c2:
        ov_cls = "metric-overdue" if ag["overdue"] > 0 else ""
        n_ov = int((cust_df["DaysDue"] > 0).sum())
        st.markdown(f"""<div class="metric-card {ov_cls}">
            <div class="metric-label">OVERDUE</div>
            <div class="metric-value">PHP {php(ag['overdue'])}</div>
            <div class="metric-sub">{n_ov} past due</div>
        </div>""", unsafe_allow_html=True)
    with c3:
        cu_cls = "metric-current" if ag["current"] > 0 else ""
        n_cu = int((cust_df["DaysDue"] <= 0).sum())
        st.markdown(f"""<div class="metric-card {cu_cls}">
            <div class="metric-label">NOT YET DUE</div>
            <div class="metric-value">PHP {php(ag['current'])}</div>
            <div class="metric-sub">{n_cu} upcoming</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── AR Aging bar chart ───────────────────────────────────
    with st.container():
        st.markdown('<div class="section-card"><div class="section-header">AR AGING — Balance distribution by age</div>', unsafe_allow_html=True)
        st.plotly_chart(render_aging_chart(ag), use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)

    # ── Invoices table ───────────────────────────────────────
    with st.container():
        col_lbl, col_export = st.columns([3, 1])
        with col_lbl:
            st.markdown(f'<div class="section-header">OPEN INVOICES — {len(cust_df)} document(s) totalling PHP {php(ag["total"])}</div>', unsafe_allow_html=True)
        with col_export:
            csv_data = cust_df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇ Export CSV", data=csv_data,
                               file_name=f"SOA_{selected_code}_{date.today()}.csv",
                               mime="text/csv")

        st.markdown(
            f'<div style="overflow-x:auto;border:1px solid #e2e8f0;border-radius:12px;">'
            f'{render_invoice_table(cust_df)}</div>',
            unsafe_allow_html=True
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Email compose ─────────────────────────────────────────
    with st.expander("✉ Compose Collection Email", expanded=False):
        default_to = cust_row.Email if pd.notna(cust_row.Email) and cust_row.Email else ""
        if not default_to:
            st.warning("⚠ No email address on file. Please enter one below.")

        col_f1, col_f2 = st.columns(2)
        with col_f1:
            email_to = st.text_input("TO *", value=default_to, placeholder="customer@email.com")
        with col_f2:
            email_cc = st.text_input("CC", value=st.session_state.get("user_email", ""), placeholder="(optional)")

        email_subj = st.text_input(
            "SUBJECT",
            value=f"Statement of Account: {cust_row.CardName} ({date.today().strftime('%B %d, %Y')})"
        )
        default_body = (
            f"Dear {cust_row.CardName},\n\n"
            f"Please find attached your Statement of Account as of {date.today().strftime('%B %d, %Y')}.\n\n"
            f"ACCOUNT SUMMARY\n"
            f"  Total Outstanding : PHP {php(ag['total'])}\n"
            f"  Overdue Amount    : PHP {php(ag['overdue'])}\n"
            f"  Not Yet Due       : PHP {php(ag['current'])}\n\n"
            f"We kindly request settlement of the overdue amount at your earliest convenience.\n\n"
            f"For payments, please deposit to our bank account and send proof of payment "
            f"to collection@vienovo.ph.\n\n"
            f"Thank you for your continued business.\n\n"
            f"Vienovo Philippines, Inc.\n"
            f"AR & Collection Department\n"
            f"Tel: +63 2 8 424 3500 | collection@vienovo.ph"
        )
        email_body = st.text_area("BODY (editable)", value=default_body, height=200)

        st.info("📎 **Branded SOA PDF** will be auto-generated and attached when you click Send.")

        col_send, col_prev = st.columns([1, 2])
        with col_send:
            if st.button("📤 Send Email with SOA PDF", type="primary", use_container_width=True):
                if not email_to or "@" not in email_to:
                    st.error("Please enter a valid email address in the TO field.")
                else:
                    with st.spinner("Generating PDF and sending email..."):
                        try:
                            # Generate PDF
                            pdf_bytes = generate_soa_pdf(
                                card_code=selected_code,
                                card_name=cust_row.CardName,
                                invoices=cust_df,
                                aging=ag,
                                as_of=date.today()
                            )
                            # Send email
                            send_soa_email(
                                to_email=email_to,
                                cc_email=email_cc,
                                subject=email_subj,
                                body=email_body,
                                pdf_bytes=pdf_bytes,
                                pdf_filename=f"SOA_{selected_code}_{date.today()}.pdf"
                            )
                            st.success(f"✅ Email with SOA PDF sent successfully to **{email_to}**!")
                        except Exception as ex:
                            st.error(f"❌ Failed to send: {ex}")

        with col_prev:
            if st.button("⬇ Download SOA PDF only", use_container_width=True):
                with st.spinner("Generating PDF..."):
                    pdf_bytes = generate_soa_pdf(
                        card_code=selected_code,
                        card_name=cust_row.CardName,
                        invoices=cust_df,
                        aging=ag,
                        as_of=date.today()
                    )
                    st.download_button(
                        "Save PDF",
                        data=pdf_bytes,
                        file_name=f"SOA_{selected_code}_{date.today()}.pdf",
                        mime="application/pdf"
                    )

# ── Auth gate (streamlit-authenticator v0.4.x API) ────────────
# v0.4+ uses session_state instead of return values
authenticator.login(location="main")

auth_status = st.session_state.get("authentication_status")
name        = st.session_state.get("name", "")
username    = st.session_state.get("username", "")

if auth_status is False:
    st.error("Incorrect username or password.")
elif auth_status is None:
    st.markdown("""
    <div style='text-align:center;margin-top:10px;'>
        <img src='https://smartonboarding.vienovo.ph/assets/Vienovo%20Logo_1760081561674-C2_Z-8a1.png'
             style='height:48px;margin-bottom:12px;'>
        <p style='color:#64748b;font-size:13px;'>Sign in to access the AR portal.</p>
    </div>
    """, unsafe_allow_html=True)
else:
    st.session_state["user_email"] = config["credentials"]["usernames"].get(username, {}).get("email", "")
        with st.sidebar:
            st.markdown(f"**Signed in as:** {name}")
            authenticator.logout("Sign Out", "sidebar")
        main()
