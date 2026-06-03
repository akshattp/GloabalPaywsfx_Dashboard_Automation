import os
import io
import pandas as pd
import streamlit as st
import plotly.express as px
from charts import plot_donut, plot_bar
from charts.theme import apply_enterprise_chart_style
from utils import human_readable_amount, render_page_header, render_kpi_grid, render_table_with_options

def render_cash_analysis_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('Cash Analysis', 'Identify cash-like flows, threshold structuring and branch cash concentration.', download_key='download_button_cash_analysis')

    default_path = "/Users/akshat/Document/Coding Project/GloabalPaywsfx_Dashboard_Automation-main/CASH ANALYSIS APRIL 2026.xlsx"
    sheet_name = 'RptTimeBasedCashAnylises'
    
    st.markdown("### Data Source")
    st.info("Upload the Cash Analysis workbook, or use the default provided file.")
    uploaded_file = st.file_uploader("Upload Cash Analysis Workbook", type=['xlsx', 'xls'], key="cash_analysis_uploader")

    df = None
    try:
        if uploaded_file is not None:
            df = pd.read_excel(io.BytesIO(uploaded_file.getvalue()), sheet_name=sheet_name)
        elif os.path.exists(default_path):
            df = pd.read_excel(default_path, sheet_name=sheet_name)
        else:
            st.warning(f"Default file not found at `{default_path}`. Please upload the file.")
            return
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return

    required_cols = ['Branch', 'Txn Type', 'Rec/Pay Amt.']
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        st.error(f"Missing required columns in dataset: {missing}")
        return

    # Clean Data
    df['Rec/Pay Amt.'] = pd.to_numeric(df['Rec/Pay Amt.'], errors='coerce').fillna(0)
    
    if 'Txn Date' in df.columns:
        df['Txn Date'] = pd.to_datetime(df['Txn Date'], errors='coerce')

    # Basic filtering strictly to PB and PS as requested
    df = df[df['Txn Type'].isin(['PB', 'PS'])]

    # UI Filters
    st.markdown("### Filters")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        branch_options = ['All'] + sorted(df['Branch'].dropna().unique().tolist())
        selected_branch = st.selectbox("Branch", branch_options, key='cash_branch_filter')
    
    with col2:
        txn_options = ['All'] + sorted(df['Txn Type'].dropna().unique().tolist())
        selected_txn = st.selectbox("Txn Type", txn_options, key='cash_txn_filter')
        
    with col3:
        if 'Txn Date' in df.columns and not df['Txn Date'].dropna().empty:
            min_date = df['Txn Date'].min().date()
            max_date = df['Txn Date'].max().date()
            date_range = st.date_input("Date Range", value=(min_date, max_date), key='cash_date_filter')
        else:
            date_range = None

    # Apply Filters
    filtered_df_cash = df.copy()
    if selected_branch != 'All':
        filtered_df_cash = filtered_df_cash[filtered_df_cash['Branch'] == selected_branch]
    if selected_txn != 'All':
        filtered_df_cash = filtered_df_cash[filtered_df_cash['Txn Type'] == selected_txn]
    if date_range is not None and len(date_range) == 2:
        start_date, end_date = date_range
        filtered_df_cash = filtered_df_cash[(filtered_df_cash['Txn Date'].dt.date >= start_date) & (filtered_df_cash['Txn Date'].dt.date <= end_date)]

    pb_df = filtered_df_cash[filtered_df_cash['Txn Type'] == 'PB']
    ps_df = filtered_df_cash[filtered_df_cash['Txn Type'] == 'PS']

    st.markdown("---")
    
    # ---------------------------------------------------------
    # PB ANALYSIS
    # ---------------------------------------------------------
    st.header("PB ANALYSIS")
    
    total_pb_txns = len(pb_df)
    total_pb_amount = pb_df['Rec/Pay Amt.'].sum()
    pb_branch_count = pb_df['Branch'].nunique()
    highest_pb_branch = pb_df.groupby('Branch')['Rec/Pay Amt.'].sum().idxmax() if not pb_df.empty else "N/A"

    render_kpi_grid([
        ('Total PB Transactions', f"{total_pb_txns:,}"),
        ('Total PB Amount', f"₹{total_pb_amount:,.2f}"),
        ('Branch Count', f"{pb_branch_count}"),
        ('Highest PB Branch', str(highest_pb_branch)),
    ])

    if not pb_df.empty:
        # PB Summary Table
        pb_summary = pb_df.groupby('Branch').agg(
            Count=('Rec/Pay Amt.', 'size'),
            RecPayAmt=('Rec/Pay Amt.', 'sum')
        ).reset_index()
        pb_summary.rename(columns={'RecPayAmt': 'Rec/Pay Amt.'}, inplace=True)
        
        pb_summary['Count %'] = (pb_summary['Count'] / total_pb_txns * 100).round(2)
        pb_summary['Rec/Pay Amt. %'] = (pb_summary['Rec/Pay Amt.'] / total_pb_amount * 100).round(2)
        pb_summary = pb_summary.sort_values('Rec/Pay Amt.', ascending=False)
        
        pb_total_row = pd.DataFrame([{
            'Branch': 'TOTAL',
            'Count': total_pb_txns,
            'Rec/Pay Amt.': total_pb_amount,
            'Count %': 100.0,
            'Rec/Pay Amt. %': 100.0
        }])
        
        pb_summary_total = pd.concat([pb_summary, pb_total_row], ignore_index=True)
        
        st.markdown("#### PB Summary Table")
        render_table_with_options(pb_summary_total, key_prefix='pb_summary_table')
        
        # PB Charts
        st.markdown("#### PB Visuals")
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(plot_bar(pb_summary.sort_values('Count', ascending=False).head(10), 'Branch', 'Count', 'Top Branches by PB Count'), use_container_width=True)
        with col2:
            st.plotly_chart(plot_bar(pb_summary.head(10), 'Branch', 'Rec/Pay Amt.', 'Top Branches by PB Amount'), use_container_width=True)
            
        st.plotly_chart(plot_donut(pb_summary, 'Branch', 'Rec/Pay Amt.', 'PB Branch Contribution %'), use_container_width=True)
        
    st.markdown("---")

    # ---------------------------------------------------------
    # PS ANALYSIS
    # ---------------------------------------------------------
    st.header("PS ANALYSIS")
    
    total_ps_txns = len(ps_df)
    total_ps_amount = ps_df['Rec/Pay Amt.'].sum()
    ps_branch_count = ps_df['Branch'].nunique()
    highest_ps_branch = ps_df.groupby('Branch')['Rec/Pay Amt.'].sum().idxmax() if not ps_df.empty else "N/A"

    render_kpi_grid([
        ('Total PS Transactions', f"{total_ps_txns:,}"),
        ('Total PS Amount', f"₹{total_ps_amount:,.2f}"),
        ('Branch Count', f"{ps_branch_count}"),
        ('Highest PS Branch', str(highest_ps_branch)),
    ])

    if not ps_df.empty:
        # PS Summary Table
        ps_summary = ps_df.groupby('Branch').agg(
            Count=('Rec/Pay Amt.', 'size'),
            RecPayAmt=('Rec/Pay Amt.', 'sum')
        ).reset_index()
        ps_summary.rename(columns={'RecPayAmt': 'Rec/Pay Amt.'}, inplace=True)
        
        ps_summary['Count %'] = (ps_summary['Count'] / total_ps_txns * 100).round(2)
        ps_summary['Rec/Pay Amt. %'] = (ps_summary['Rec/Pay Amt.'] / total_ps_amount * 100).round(2)
        ps_summary = ps_summary.sort_values('Rec/Pay Amt.', ascending=False)
        
        ps_total_row = pd.DataFrame([{
            'Branch': 'TOTAL',
            'Count': total_ps_txns,
            'Rec/Pay Amt.': total_ps_amount,
            'Count %': 100.0,
            'Rec/Pay Amt. %': 100.0
        }])
        
        ps_summary_total = pd.concat([ps_summary, ps_total_row], ignore_index=True)
        
        st.markdown("#### PS Summary Table")
        render_table_with_options(ps_summary_total, key_prefix='ps_summary_table')
        
        # PS Charts
        st.markdown("#### PS Visuals")
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(plot_bar(ps_summary.sort_values('Count', ascending=False).head(10), 'Branch', 'Count', 'Top Branches by PS Count'), use_container_width=True)
        with col2:
            st.plotly_chart(plot_bar(ps_summary.head(10), 'Branch', 'Rec/Pay Amt.', 'Top Branches by PS Amount'), use_container_width=True)
            
        st.plotly_chart(plot_donut(ps_summary, 'Branch', 'Rec/Pay Amt.', 'PS Branch Contribution %'), use_container_width=True)

    st.markdown("---")

    # ---------------------------------------------------------
    # PS HIGH VALUE CASH ALERTS
    # ---------------------------------------------------------
    st.header("PS HIGH VALUE CASH ALERTS")
    st.info("Flagged all PS transactions where Rec/Pay Amt. > 49,000")
    
    ps_alerts = ps_df[ps_df['Rec/Pay Amt.'] > 49000].copy()
    
    alert_txns = len(ps_alerts)
    alert_amount = ps_alerts['Rec/Pay Amt.'].sum()
    alert_branches = ps_alerts['Branch'].nunique()
    
    if alert_txns > 0:
        highest_alert_row = ps_alerts.loc[ps_alerts['Rec/Pay Amt.'].idxmax()]
        highest_alert_desc = f"{highest_alert_row['Branch']} (₹{highest_alert_row['Rec/Pay Amt.']:,.2f})"
    else:
        highest_alert_desc = "N/A"

    render_kpi_grid([
        ('Alert Transaction Count', f"{alert_txns:,}"),
        ('Alert Amount', f"₹{alert_amount:,.2f}"),
        ('Branches Involved', f"{alert_branches}"),
        ('Highest Alert Transaction', highest_alert_desc),
    ])

    if alert_txns > 0:
        st.markdown("#### Alert Table")
        
        alert_cols = ['Branch', 'Party', 'Txn Date', 'Doc.No.', 'Net Amt.', 'Rec/Pay Amt.', 'User Name']
        # Use available columns if some are missing
        display_alert_cols = [c for c in alert_cols if c in ps_alerts.columns]
        
        alert_table_df = ps_alerts[display_alert_cols].sort_values('Rec/Pay Amt.', ascending=False)
        render_table_with_options(alert_table_df, key_prefix='ps_alerts_table')
        
        st.markdown("#### Alert Charts")
        alert_summary = ps_alerts.groupby('Branch')['Rec/Pay Amt.'].agg(['size', 'sum']).reset_index()
        alert_summary.rename(columns={'size': 'Count', 'sum': 'Alert Amount'}, inplace=True)
        
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(plot_bar(alert_summary.sort_values('Count', ascending=False), 'Branch', 'Count', 'Alert Branch Distribution (Count)'), use_container_width=True)
        with col2:
            st.plotly_chart(plot_bar(alert_summary.sort_values('Alert Amount', ascending=False), 'Branch', 'Alert Amount', 'Alert Amount by Branch'), use_container_width=True)
            
        if 'Txn Date' in ps_alerts.columns:
            date_trend = ps_alerts.groupby(ps_alerts['Txn Date'].dt.date)['Rec/Pay Amt.'].sum().reset_index()
            date_trend.rename(columns={'Txn Date': 'Date', 'Rec/Pay Amt.': 'Alert Amount'}, inplace=True)
            fig_trend = px.line(date_trend, x='Date', y='Alert Amount', title='Alert Trend by Date')
            fig_trend = apply_enterprise_chart_style(fig_trend)
            st.plotly_chart(fig_trend, use_container_width=True)

