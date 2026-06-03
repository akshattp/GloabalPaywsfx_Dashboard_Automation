import streamlit as st
import pandas as pd
from utils import render_page_header, render_download_button, render_kpi_grid, render_table_with_options, human_readable_amount
from charts import plot_bar


def render_mltf_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('MLTF', 'Money Laundering and Terrorist Financing risk review.', df=filtered_df, download_key='download_button_mltf')

    ml_df = filtered_df[filtered_df['Risk  Category'].astype(str).str.contains('HIGH|MEDIUM', case=False, na=False)] if 'Risk  Category' in filtered_df.columns else filtered_df.iloc[0:0]
    if 'OFAC _ FATF' in filtered_df.columns:
        fatf_df = filtered_df[filtered_df['OFAC _ FATF'].astype(str).str.contains(r'FATF|OFAC|FLAG|YES', case=False, na=False)]
        ml_df = pd.concat([ml_df, fatf_df], ignore_index=True)
    ml_df = ml_df.drop_duplicates() if not ml_df.empty else ml_df

    render_kpi_grid([
        ('MLTF-related Records', len(ml_df)),
        ('MLTF Amount', human_readable_amount(ml_df['Net Amt'].sum(min_count=1))),
    ])

    if ml_df.empty:
        st.info('No MLTF-related records found under current filters.')
        return

    if 'Corporate' in ml_df.columns:
        corporate_summary = ml_df.groupby('Corporate').agg(Total_Amount=('Net Amt', 'sum')).reset_index().sort_values('Total_Amount', ascending=False).head(20)
        st.plotly_chart(plot_bar(corporate_summary, 'Corporate', 'Total_Amount', 'Top MLTF Corporates', orientation='h'), use_container_width=True)

    render_table_with_options(ml_df.sort_values('Net Amt', ascending=False), key_prefix='mltf_records')
