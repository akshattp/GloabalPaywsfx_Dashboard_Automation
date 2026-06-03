import os
import io
import pandas as pd
import streamlit as st
import plotly.express as px
from charts import plot_donut, plot_bar
from charts.theme import apply_enterprise_chart_style
from utils import human_readable_amount, render_page_header, render_kpi_grid, render_table_with_options

def render_currency_ratio_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('Currency Ratio Analysis', 'Currency mix and replenishment ratio analysis for the month.', download_key='download_button_currency_ratio')

    default_path = "/Users/akshat/Document/Coding Project/GloabalPaywsfx_Dashboard_Automation-main/CURRENCY RATIO APRIL 2026.xlsx"
    sheet_name = 'ImportFromExcel(164)'
    
    st.markdown("### Data Source")
    st.info("Upload the Currency Ratio workbook, or use the default provided file.")
    uploaded_file = st.file_uploader("Upload Currency Ratio Workbook", type=['xlsx', 'xls'], key="currency_ratio_uploader")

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

    required_cols = ['LOCATION', 'RETAIL SALES', 'TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE']
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        st.error(f"Missing required columns in dataset: {missing}")
        return

    df['RETAIL SALES'] = pd.to_numeric(df['RETAIL SALES'], errors='coerce').fillna(0)
    df['TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE'] = pd.to_numeric(df['TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE'], errors='coerce').fillna(0)
    
    df['Retail Sales %'] = (df['RETAIL SALES'] / df['TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE']) * 100
    df['Retail Sales %'] = df['Retail Sales %'].fillna(0)
    df.loc[df['Retail Sales %'] == float('inf'), 'Retail Sales %'] = 100.0
    
    # KPIs
    total_retail = df['RETAIL SALES'].sum()
    total_bulk = df['TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE'].sum()
    overall_ratio = (total_retail / total_bulk * 100) if total_bulk else 0
    
    valid_ratio_df = df[df['TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE'] > 0]
    
    highest_row = valid_ratio_df.loc[valid_ratio_df['Retail Sales %'].idxmax()] if not valid_ratio_df.empty else None
    lowest_row = valid_ratio_df.loc[valid_ratio_df['Retail Sales %'].idxmin()] if not valid_ratio_df.empty else None

    exception_high = df[df['Retail Sales %'] > 100]
    exception_low = df[(df['Retail Sales %'] < 25) & (df['TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE'] > 0)]

    render_kpi_grid([
        ('Total Retail Sales', f"₹{total_retail:,.2f}"),
        ('Total Bulk Purchase', f"₹{total_bulk:,.2f}"),
        ('Overall Retail Sales Ratio', f"{overall_ratio:.2f}%"),
        ('Exception Branches', f"{len(exception_high) + len(exception_low)}"),
    ])

    if highest_row is not None and lowest_row is not None:
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Highest Ratio Branch", highest_row['LOCATION'], f"{highest_row['Retail Sales %']:.2f}%")
        with col2:
            st.metric("Lowest Ratio Branch", lowest_row['LOCATION'], f"{lowest_row['Retail Sales %']:.2f}%")

    st.markdown("---")

    # Exception Flags
    if not exception_high.empty or not exception_low.empty:
        st.markdown("### Exception Flags")
        c1, c2 = st.columns(2)
        with c1:
            if not exception_high.empty:
                st.warning(f"**{len(exception_high)} Branches with Ratio > 100%**")
                st.dataframe(exception_high[['LOCATION', 'Retail Sales %']].sort_values('Retail Sales %', ascending=False), hide_index=True)
        with c2:
            if not exception_low.empty:
                st.info(f"**{len(exception_low)} Branches with Ratio < 25%**")
                st.dataframe(exception_low[['LOCATION', 'Retail Sales %']].sort_values('Retail Sales %', ascending=True), hide_index=True)
        st.markdown("---")

    table_df = df[['LOCATION', 'RETAIL SALES', 'TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE', 'Retail Sales %']].copy()
    table_df.rename(columns={
        'RETAIL SALES': 'Retail Sales',
        'TOTAL BULK PURCHASE EXCLUDING FRANCHISEE PURCHASE': 'Bulk Purchase'
    }, inplace=True)
    
    table_df['Retail Contribution %'] = (table_df['Retail Sales'] / total_retail * 100).fillna(0)
    table_df['Bulk Contribution %'] = (table_df['Bulk Purchase'] / total_bulk * 100).fillna(0)

    table_df['Retail Sales %'] = table_df['Retail Sales %'].round(2)
    table_df['Retail Contribution %'] = table_df['Retail Contribution %'].round(2)
    table_df['Bulk Contribution %'] = table_df['Bulk Contribution %'].round(2)
    table_df = table_df.sort_values('Retail Sales', ascending=False)

    st.markdown("### Analytics Visuals")
    
    # Chart 1: Top 10 Branches by Retail Sales %
    top_10 = table_df.sort_values('Retail Sales %', ascending=False).head(10)
    fig_top10 = plot_bar(top_10, 'LOCATION', 'Retail Sales %', 'Top 10 Branches by Retail Sales %')
    st.plotly_chart(fig_top10, use_container_width=True)

    # Chart 2: Branch-wise Retail Sales %
    fig_branch = plot_bar(table_df.sort_values('Retail Sales %', ascending=True), 'LOCATION', 'Retail Sales %', 'Branch-wise Retail Sales %', orientation='h')
    st.plotly_chart(fig_branch, use_container_width=True)

    # Chart 3: Retail Sales vs Bulk Purchase
    melted = table_df.melt(id_vars=['LOCATION'], value_vars=['Retail Sales', 'Bulk Purchase'], var_name='Type', value_name='Amount')
    fig_grouped = px.bar(melted, x='LOCATION', y='Amount', color='Type', barmode='group', title='Retail Sales vs Bulk Purchase')
    fig_grouped = apply_enterprise_chart_style(fig_grouped)
    st.plotly_chart(fig_grouped, use_container_width=True)

    # Chart 4: Branch Contribution to Retail Sales
    fig_donut = plot_donut(table_df, 'LOCATION', 'Retail Sales', 'Branch Contribution to Retail Sales')
    st.plotly_chart(fig_donut, use_container_width=True)

    st.markdown("---")
    st.markdown("### Branch Currency Ratio Table")
    
    total_row = pd.DataFrame([{
        'LOCATION': 'TOTAL',
        'Retail Sales': total_retail,
        'Bulk Purchase': total_bulk,
        'Retail Sales %': round(overall_ratio, 2),
        'Retail Contribution %': 100.0,
        'Bulk Contribution %': 100.0
    }])
    table_df_with_total = pd.concat([table_df, total_row], ignore_index=True)

    render_table_with_options(table_df_with_total, key_prefix='currency_ratio_table')
