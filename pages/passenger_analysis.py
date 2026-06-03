import streamlit as st
import pandas as pd
import numpy as np
import re
from utils import human_readable_amount, render_table_with_options, render_kpi_grid


def _classify_doc_type(pax_id_clean):
    """Classifies a cleaned PAX ID into PAN, PASSPORT, BLANK, or INVALID."""
    if pd.isna(pax_id_clean) or pax_id_clean == '':
        return 'BLANK'
    
    # Regex for PAN
    if re.match(r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$', pax_id_clean):
        return 'PAN'
        
    # Regex for Passport (New and Old formats)
    if re.match(r'^[A-Z][0-9]{7}$', pax_id_clean) or re.match(r'^[A-Z]{1,2}[0-9]{6,8}$', pax_id_clean):
        return 'PASSPORT'
        
    return 'INVALID'


def _prepare_passenger_data(df: pd.DataFrame) -> pd.DataFrame:
    """Prepares the dataframe with standardized and validated passenger columns."""
    work_df = df.copy()

    # Standardize and Validate PAXIDNO (Passport)
    if 'Passport' in work_df.columns:
        work_df['PAXIDNO_CLEAN'] = work_df['Passport'].astype(str).str.strip().str.upper().replace('NAN', np.nan).replace('', np.nan)
    else:
        work_df['Passport'] = np.nan
        work_df['PAXIDNO_CLEAN'] = np.nan

    # Create DOC_TYPE
    work_df['DOC_TYPE'] = work_df['PAXIDNO_CLEAN'].apply(_classify_doc_type)
    
    # For compatibility with existing anomaly rules, PAX_VALID is considered a valid PAN
    work_df['PAX_VALID'] = work_df['DOC_TYPE'].isin(['PAN', 'PASSPORT'])

    # Validation Output
    print("\nDOC_TYPE DISTRIBUTION")
    print("=" * 50)
    doc_type_dist = work_df["DOC_TYPE"].value_counts(dropna=False)
    print(doc_type_dist)
    print(f"Validation: Sum of DOC_TYPE counts ({doc_type_dist.sum()}) == Total Records ({len(work_df)}) -> {doc_type_dist.sum() == len(work_df)}")
    print("=" * 50)

    # Standardize and Validate MOBILENO
    if 'MOBILENO' in work_df.columns:
        work_df['MOBILE_CLEAN'] = work_df['MOBILENO'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True).replace('NAN', np.nan)
        work_df['MOBILE_VALID'] = work_df['MOBILE_CLEAN'].str.match(r'^[6-9][0-9]{9}$', na=False)
    else:
        work_df['MOBILENO'] = np.nan
        work_df['MOBILE_CLEAN'] = np.nan
        work_df['MOBILE_VALID'] = False

    # Standardize and Validate EMAILID
    if 'EMAILID' in work_df.columns:
        work_df['EMAIL_CLEAN'] = work_df['EMAILID'].astype(str).str.strip().str.lower().replace('nan', np.nan)
        work_df['EMAIL_VALID'] = work_df['EMAIL_CLEAN'].str.match(r'^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$', na=False)
    else:
        work_df['EMAILID'] = np.nan
        work_df['EMAIL_CLEAN'] = np.nan
        work_df['EMAIL_VALID'] = False
        
    # Missing KYC Flag
    work_df['MISSING_KYC'] = work_df['PAXIDNO_CLEAN'].isna() | work_df['EMAIL_CLEAN'].isna() | work_df['MOBILE_CLEAN'].isna()

    return work_df

def _render_kpis(df: pd.DataFrame):
    """Renders the main KPI section for passenger analysis."""
    st.markdown("### Passenger Data Quality Overview")
    total_records = len(df)

    # Calculate counts for each DOC_TYPE
    doc_type_counts = df['DOC_TYPE'].value_counts()
    pan_count = doc_type_counts.get('PAN', 0)
    passport_count = doc_type_counts.get('PASSPORT', 0)
    invalid_count = doc_type_counts.get('INVALID', 0)
    blank_count = doc_type_counts.get('BLANK', 0)

    # Calculate percentages
    pan_pct = (pan_count / total_records * 100) if total_records > 0 else 0
    passport_pct = (passport_count / total_records * 100) if total_records > 0 else 0
    invalid_pct = (invalid_count / total_records * 100) if total_records > 0 else 0
    blank_pct = (blank_count / total_records * 100) if total_records > 0 else 0

    # Most Frequent Identity
    most_freq_pax_id = 'N/A'
    most_freq_pax_name = 'N/A'
    most_freq_doc_type = 'N/A'
    most_freq_count = 0
    most_freq_pct = 0
    
    non_blank_df = df[df['DOC_TYPE'] != 'BLANK']
    if not non_blank_df.empty:
        freq_series = non_blank_df['PAXIDNO_CLEAN'].value_counts()
        if not freq_series.empty:
            most_freq_pax_id = freq_series.index[0]
            most_freq_count = freq_series.iloc[0]
            most_freq_pct = (most_freq_count / total_records * 100) if total_records > 0 else 0
            
            # Get name and doc_type for the most frequent ID
            record = df[df['PAXIDNO_CLEAN'] == most_freq_pax_id].iloc[0]
            most_freq_pax_name = record['Passenger Name'] if 'Passenger Name' in record else 'N/A'
            most_freq_doc_type = record['DOC_TYPE']

    kpi_cols1 = st.columns(3)
    kpi_cols1[0].metric("Total Records", f"{total_records:,}")
    kpi_cols1[1].metric("PAN Card IDs", f"{pan_count:,}", f"{pan_pct:.1f}% of Total")
    kpi_cols1[2].metric("Passport IDs", f"{passport_count:,}", f"{passport_pct:.1f}% of Total")

    kpi_cols2 = st.columns(3)
    kpi_cols2[0].metric("Invalid / Unknown IDs", f"{invalid_count:,}", f"-{invalid_pct:.1f}% of Total")
    kpi_cols2[1].metric("Blank IDs", f"{blank_count:,}", f"-{blank_pct:.1f}% of Total")
    
    with kpi_cols2[2]:
        st.markdown(f"""
        <div class="metric-container" style="text-align: center; height: 100%;">
            <div style="font-size: 0.8rem; color: #888;">MOST FREQUENT IDENTITY</div>
            <div style="font-size: 1.1rem; font-weight: bold; padding-top: 5px;">{most_freq_pax_id} ({most_freq_doc_type})</div>
            <div style="font-size: 0.9rem;">{most_freq_pax_name}</div>
            <div style="font-size: 0.9rem; padding-top: 5px;">{most_freq_count} times ({most_freq_pct:.1f}%)</div>
        </div>
        """, unsafe_allow_html=True)

def _render_investigation_expander(title: str, rule_key: str, flagged_df: pd.DataFrame, description: str, display_cols: list):
    """A generic expander for displaying anomaly rule results."""
    with st.expander(f"**{title}** ({len(flagged_df):,} records)"):
        st.markdown(description)
        if flagged_df.empty:
            st.success("No anomalies detected for this rule.")
        else:
            with st.expander("View Records"):
                display_data = flagged_df[display_cols].copy()
                if 'Passport' in display_data.columns:
                    display_data.rename(columns={'Passport': 'PAXIDNO'}, inplace=True)
                render_table_with_options(display_data, key_prefix=rule_key)

def _detect_anomalies(df: pd.DataFrame):
    """Container for all anomaly detection rules."""
    st.markdown("---")
    st.markdown("### Passenger Anomaly Detection")

    # Rule A: Same PAXIDNO, Different EMAILID
    pax_grouped_email = df.dropna(subset=['PAXIDNO_CLEAN', 'EMAIL_CLEAN']).groupby('PAXIDNO_CLEAN')['EMAIL_CLEAN'].nunique()
    suspicious_pax_email = pax_grouped_email[pax_grouped_email > 1].index
    rule_a_df = df[df['PAXIDNO_CLEAN'].isin(suspicious_pax_email)].sort_values(['PAXIDNO_CLEAN', 'EMAIL_CLEAN'])
    _render_investigation_expander("Rule A: Same PAX ID, Different Emails", "rule_a", rule_a_df,
                                   "Passengers with a single ID (PAN/Passport) associated with multiple distinct email addresses.",
                                   ['Passenger Name', 'Passport', 'EMAILID', 'Branch Name', 'Date', 'DOC_TYPE'])

    # Rule B: Same PAXIDNO, Different PAXNAME
    pax_grouped_name = df.dropna(subset=['PAXIDNO_CLEAN', 'Passenger Name']).groupby('PAXIDNO_CLEAN')['Passenger Name'].nunique()
    suspicious_pax_name = pax_grouped_name[pax_grouped_name > 1].index
    rule_b_df = df[df['PAXIDNO_CLEAN'].isin(suspicious_pax_name)].sort_values(['PAXIDNO_CLEAN', 'Passenger Name'])
    _render_investigation_expander("Rule B: Same PAX ID, Different Names", "rule_b", rule_b_df,
                                   "A single ID (PAN/Passport) associated with multiple distinct passenger names.",
                                   ['Passport', 'Passenger Name', 'Branch Name', 'Date', 'DOC_TYPE'])

    # Rule C: Same PAXIDNO, Different MOBILENO
    pax_grouped_mobile = df.dropna(subset=['PAXIDNO_CLEAN', 'MOBILE_CLEAN']).groupby('PAXIDNO_CLEAN')['MOBILE_CLEAN'].nunique()
    suspicious_pax_mobile = pax_grouped_mobile[pax_grouped_mobile > 1].index
    rule_c_df = df[df['PAXIDNO_CLEAN'].isin(suspicious_pax_mobile)].sort_values(['PAXIDNO_CLEAN', 'MOBILE_CLEAN'])
    _render_investigation_expander("Rule C: Same PAX ID, Different Mobiles", "rule_c", rule_c_df,
                                   "A single ID (PAN/Passport) associated with multiple distinct mobile numbers.",
                                   ['Passenger Name', 'Passport', 'MOBILENO', 'Branch Name', 'Date', 'DOC_TYPE'])

    # Rule D: Has EMAILID/PAXNAME, Missing PAXIDNO
    rule_d_df = df[df['EMAIL_CLEAN'].notna() & df['Passenger Name'].notna() & df['PAXIDNO_CLEAN'].isna()]
    _render_investigation_expander("Rule D: Missing PAX ID with Contact Info", "rule_d", rule_d_df,
                                   "Records where passenger name and email are present, but the PAX ID is missing.",
                                   ['Passenger Name', 'EMAILID', 'MOBILENO', 'Branch Name', 'Date'])

    # Rule E: Same EMAILID, Different PAXIDNO
    email_grouped_pax = df.dropna(subset=['EMAIL_CLEAN', 'PAXIDNO_CLEAN']).groupby('EMAIL_CLEAN')['PAXIDNO_CLEAN'].nunique()
    suspicious_email_pax = email_grouped_pax[email_grouped_pax > 1].index
    rule_e_df = df[df['EMAIL_CLEAN'].isin(suspicious_email_pax)].sort_values(['EMAIL_CLEAN', 'PAXIDNO_CLEAN'])
    _render_investigation_expander("Rule E: Same Email, Different PAX IDs", "rule_e", rule_e_df,
                                   "A single email address associated with multiple distinct PAX IDs, indicating potential identity sharing.",
                                   ['EMAIL_CLEAN', 'Passenger Name', 'Passport', 'Branch Name', 'Date', 'DOC_TYPE'])

    # Rule F: Same MOBILENO, Different PAXIDNO
    mobile_grouped_pax = df.dropna(subset=['MOBILE_CLEAN', 'PAXIDNO_CLEAN']).groupby('MOBILE_CLEAN')['PAXIDNO_CLEAN'].nunique()
    suspicious_mobile_pax = mobile_grouped_pax[mobile_grouped_pax > 1].index
    rule_f_df = df[df['MOBILE_CLEAN'].isin(suspicious_mobile_pax)].sort_values(['MOBILE_CLEAN', 'PAXIDNO_CLEAN'])
    _render_investigation_expander("Rule F: Same Mobile, Different PAX IDs", "rule_f", rule_f_df,
                                   "A single mobile number associated with multiple distinct PAX IDs.",
                                   ['MOBILE_CLEAN', 'Passenger Name', 'Passport', 'Branch Name', 'Date', 'DOC_TYPE'])

    # Rule G: Same EMAILID, Different PAXNAME
    email_grouped_name = df.dropna(subset=['EMAIL_CLEAN', 'Passenger Name']).groupby('EMAIL_CLEAN')['Passenger Name'].nunique()
    suspicious_email_name = email_grouped_name[email_grouped_name > 1].index
    rule_g_df = df[df['EMAIL_CLEAN'].isin(suspicious_email_name)].sort_values(['EMAIL_CLEAN', 'Passenger Name'])
    _render_investigation_expander("Rule G: Same Email, Different Names", "rule_g", rule_g_df,
                                   "A single email address associated with multiple distinct passenger names.",
                                   ['EMAIL_CLEAN', 'Passenger Name', 'Passport', 'Branch Name', 'Date', 'DOC_TYPE'])

    # Rule H: Same MOBILENO, Different PAXNAME
    mobile_grouped_name = df.dropna(subset=['MOBILE_CLEAN', 'Passenger Name']).groupby('MOBILE_CLEAN')['Passenger Name'].nunique()
    suspicious_mobile_name = mobile_grouped_name[mobile_grouped_name > 1].index
    rule_h_df = df[df['MOBILE_CLEAN'].isin(suspicious_mobile_name)].sort_values(['MOBILE_CLEAN', 'Passenger Name'])
    _render_investigation_expander("Rule H: Same Mobile, Different Names", "rule_h", rule_h_df,
                                   "A single mobile number associated with multiple distinct passenger names.",
                                   ['MOBILE_CLEAN', 'Passenger Name', 'Passport', 'Branch Name', 'Date', 'DOC_TYPE'])

    # Rule I: Frequent Passenger Activity
    with st.expander("**Rule I: Frequent Passenger Activity**"):
        threshold = st.number_input("Transaction Count Threshold", min_value=2, value=10, step=1, key="rule_i_thresh")
        pax_counts = df['PAXIDNO_CLEAN'].value_counts()
        frequent_pax = pax_counts[pax_counts > threshold].index
        rule_i_df = df[df['PAXIDNO_CLEAN'].isin(frequent_pax)]
        st.markdown(f"Passengers with more than **{threshold}** transactions.")
        if rule_i_df.empty:
            st.success("No passengers exceeded the transaction threshold.")
        else:
            with st.expander("View Records"):
                render_table_with_options(rule_i_df, key_prefix="rule_i")

    # Rule J: Missing KYC
    rule_j_df = df[df['MISSING_KYC']]
    _render_investigation_expander("Rule J: Missing KYC", "rule_j", rule_j_df,
                                   "Records missing one or more of: PAX ID, Email, or Mobile.",
                                   ['Passenger Name', 'Passport', 'EMAILID', 'MOBILENO', 'Branch Name', 'Date'])

def _render_branch_quality(df: pd.DataFrame):
    """Renders the branch data quality analysis section."""
    st.markdown("---")
    st.markdown("### Branch Data Quality Analysis")

    if 'Branch Name' not in df.columns:
        st.warning("Branch Name column not found, cannot perform branch quality analysis.")
        return

    branch_summary = df.groupby('Branch Name').agg(
        Total_Records=('Date', 'size'),
        Invalid_ID=('PAX_VALID', lambda x: (~x).sum()),
        Invalid_Mobile=('MOBILE_VALID', lambda x: (~x).sum()),
        Invalid_Email=('EMAIL_VALID', lambda x: (~x).sum()),
        Missing_KYC=('MISSING_KYC', 'sum')
    ).reset_index()

    branch_summary['Total_Issues'] = (
        branch_summary['Invalid_ID'] +
        branch_summary['Invalid_Mobile'] +
        branch_summary['Invalid_Email'] +
        branch_summary['Missing_KYC']
    )
    
    branch_summary = branch_summary.sort_values('Total_Issues', ascending=False)

    # KPIs for worst branches
    kpi_cols = st.columns(4)
    if not branch_summary.empty:
        worst_id = branch_summary.sort_values('Invalid_ID', ascending=False).iloc[0]
        kpi_cols[0].metric("Worst Branch (Invalid ID)", worst_id['Branch Name'], f"{worst_id['Invalid_ID']:,} invalid")

        worst_mobile = branch_summary.sort_values('Invalid_Mobile', ascending=False).iloc[0]
        kpi_cols[1].metric("Worst Branch (Invalid Mobile)", worst_mobile['Branch Name'], f"{worst_mobile['Invalid_Mobile']:,} invalid")

        worst_email = branch_summary.sort_values('Invalid_Email', ascending=False).iloc[0]
        kpi_cols[2].metric("Worst Branch (Invalid Email)", worst_email['Branch Name'], f"{worst_email['Invalid_Email']:,} invalid")

        worst_kyc = branch_summary.sort_values('Missing_KYC', ascending=False).iloc[0]
        kpi_cols[3].metric("Worst Branch (Missing KYC)", worst_kyc['Branch Name'], f"{worst_kyc['Missing_KYC']:,} missing")

    # Branch Quality Summary Table
    st.markdown("#### Branch Quality Summary Table")
    st.dataframe(
        branch_summary.style.format({
            'Total_Records': '{:,}',
            'Invalid_ID': '{:,}',
            'Invalid_Mobile': '{:,}',
            'Invalid_Email': '{:,}',
            'Missing_KYC': '{:,}',
            'Total_Issues': '{:,}',
        }).background_gradient(cmap='Reds', subset=['Total_Issues']),
        use_container_width=True,
        hide_index=True
    )

def render_passenger_analysis_page(filtered_df: pd.DataFrame, risk_df: pd.DataFrame, risk_flags: list[str]):
    """Main function to render the Passenger Analysis page."""
    st.title("Passenger Analysis")
    st.markdown("Identify data quality issues, potential duplicate identities, and suspicious customer profiling patterns.")

    if filtered_df.empty:
        st.warning("No data available for the current filter selection.")
        return

    # Prepare data with validations
    with st.spinner("Analyzing passenger data..."):
        passenger_df = _prepare_passenger_data(filtered_df)

    # Render KPIs
    _render_kpis(passenger_df)

    # Section 1: Valid vs Invalid PAX
    st.markdown("---")
    col1, col2 = st.columns([1, 2])
    with col1:
        st.markdown("### PAX ID Records Explorer")
    with col2:
        view_mode = st.radio(
            "Select view:",
            ("PAN Card", "Passport Number", "Unknown / Invalid"),
            horizontal=True,
            key="pax_view_toggle",
            label_visibility="collapsed"
        )

    if view_mode == "PAN Card":
        display_df = passenger_df[passenger_df['DOC_TYPE'] == 'PAN']
    elif view_mode == "Passport Number":
        display_df = passenger_df[passenger_df['DOC_TYPE'] == 'PASSPORT']
    else: # "Unknown / Invalid"
        display_df = passenger_df[passenger_df['DOC_TYPE'].isin(['INVALID', 'BLANK'])]

    with st.expander("View Records", expanded=False):
        table_data = display_df[['Passenger Name', 'Passport', 'DOC_TYPE', 'Branch Name', 'Date']].copy()
        table_data.rename(columns={'Passport': 'PAXIDNO'}, inplace=True)
        render_table_with_options(
            table_data,
            key_prefix="pax_explorer"
        )


    # Section 1.1: Mobile Number Records Explorer
    st.markdown("---")
    col1, col2 = st.columns([1, 2])
    with col1:
        st.markdown("### Mobile Number Records Explorer")
    with col2:
        mobile_view_mode = st.radio(
            "Select view:",
            ("Valid", "Invalid", "Blank"),
            horizontal=True,
            key="mobile_view_toggle",
            label_visibility="collapsed"
        )
    
    if mobile_view_mode == "Valid":
        mobile_display_df = passenger_df[passenger_df['MOBILE_VALID']]
    elif mobile_view_mode == "Invalid":
        mobile_display_df = passenger_df[~passenger_df['MOBILE_VALID'] & passenger_df['MOBILE_CLEAN'].notna()]
    else: # "Blank"
        mobile_display_df = passenger_df[passenger_df['MOBILE_CLEAN'].isna()]
    
    with st.expander("View Records", expanded=False):
        mobile_table_data = mobile_display_df[['Passenger Name', 'MOBILENO', 'Branch Name', 'Date']].copy()
        render_table_with_options(
            mobile_table_data,
            key_prefix="mobile_explorer"
        )

    # Section 1.2: Email Records Explorer
    st.markdown("---")
    col1, col2 = st.columns([1, 2])
    with col1:
        st.markdown("### Email Records Explorer")
    with col2:
        email_view_mode = st.radio(
            "Select view:",
            ("Valid", "Invalid", "Blank"),
            horizontal=True,
            key="email_view_toggle",
            label_visibility="collapsed"
        )
    
    if email_view_mode == "Valid":
        email_display_df = passenger_df[passenger_df['EMAIL_VALID']]
    elif email_view_mode == "Invalid":
        email_display_df = passenger_df[~passenger_df['EMAIL_VALID'] & passenger_df['EMAIL_CLEAN'].notna()]
    else: # "Blank"
        email_display_df = passenger_df[passenger_df['EMAIL_CLEAN'].isna()]
    
    with st.expander("View Records", expanded=False):
        email_table_data = email_display_df[['Passenger Name', 'EMAILID', 'Branch Name', 'Date']].copy()
        render_table_with_options(
            email_table_data,
            key_prefix="email_explorer"
        )

    # Section 2: Anomaly Detection
    _detect_anomalies(passenger_df)

    # Section 3: Branch Quality
    _render_branch_quality(passenger_df)