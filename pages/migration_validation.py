import streamlit as st
import pandas as pd
from utils import human_readable_amount

def render_migration_validation_page(df: pd.DataFrame, source_row_count: int):
    st.title("Migration Validation Dashboard")
    st.info("This page validates the canonical dataset created from the raw TXN LINE MIS source.")

    st.markdown("### Row Count Validation")
    cols = st.columns(2)
    cols[0].metric("Source TXN MIS Row Count", f"{source_row_count:,}")
    cols[1].metric("Canonical Dataset Row Count", f"{len(df):,}")
    if source_row_count == len(df):
        st.success("✅ Row count is consistent throughout the pipeline.")
    else:
        st.error(f"🚨 Row count mismatch! Source: {source_row_count}, Canonical: {len(df)}")

    st.markdown("---")
    st.markdown("### Key Metrics from Canonical Dataset")
    
    kpi_cols = st.columns(4)
    kpi_cols[0].metric("Total Net Amount", human_readable_amount(df['Net Amt'].sum()))
    kpi_cols[1].metric("Distinct Products", df['Product'].nunique())
    kpi_cols[2].metric("Distinct Segments", df['Segments'].nunique())
    kpi_cols[3].metric("Distinct Transaction Types", df['Txn Type'].nunique())

    st.markdown("---")
    st.markdown("### Risk Category Distribution")
    risk_counts = df['Risk  Category'].value_counts()
    risk_cols = st.columns(4)
    risk_cols[0].metric("High Risk Count", f"{risk_counts.get('High', 0):,}")
    risk_cols[1].metric("Medium Risk Count", f"{risk_counts.get('Medium', 0):,}")
    risk_cols[2].metric("Low Risk Count", f"{risk_counts.get('Low', 0):,}")
    risk_cols[3].metric("Unknown Risk Count", f"{risk_counts.get('Unknown', 0):,}")

    st.markdown("---")
    st.markdown("### Compliance Flag Counts")
    
    ofac_fatf_counts = df['OFAC _ FATF'].value_counts()
    
    flag_cols = st.columns(4)
    flag_cols[0].metric("High Value Transaction (>25k) Count", f"{df['High Value Transaction'].sum():,}")
    flag_cols[1].metric("FATF Count", f"{ofac_fatf_counts.get('FATF', 0):,}")
    flag_cols[2].metric("OFAC Count", f"{ofac_fatf_counts.get('OFAC', 0):,}")
    flag_cols[3].metric("CIS Country Count", f"{ofac_fatf_counts.get('CIS COUNTRIES', 0):,}")

    st.markdown("---")
    st.markdown("### Distinct Values for Key Fields")
    
    exp_cols = st.columns(3)
    with exp_cols[0]:
        with st.expander("Distinct Segments"):
            st.dataframe(df['Segments'].dropna().unique())
    with exp_cols[1]:
        with st.expander("Distinct Transaction Types"):
            st.dataframe(df['Txn Type'].dropna().unique())
    with exp_cols[2]:
        with st.expander("Distinct Countries"):
            st.dataframe(df['Visiting Country'].dropna().unique())
            
    st.markdown("---")
    st.subheader("Canonical Dataset Preview")
    st.dataframe(df.head(100))