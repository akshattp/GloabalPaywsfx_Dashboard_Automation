import streamlit as st
from utils import render_page_header, render_download_button, render_table_with_options


def render_vrm_summary_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('VRM Summary', 'VRM executive summary of flagged country and agent activity.', df=filtered_df, download_key='download_button_vrm_summary')

    if filtered_df.empty:
        st.info('No transactions available for VRM summary.')
        return

    if 'Agent Name' in filtered_df.columns:
        agent_summary = filtered_df.groupby('Agent Name').agg(Total_Amount=('Net Amt', 'sum'), Count=('Net Amt', 'size')).reset_index().sort_values('Total_Amount', ascending=False).head(20)
        st.subheader('Agent Contribution Summary')
        render_table_with_options(agent_summary, key_prefix='vrm_summary_agent')

    if 'Visiting Country' in filtered_df.columns:
        country_summary = filtered_df.groupby('Visiting Country').agg(Total_Amount=('Net Amt', 'sum'), Count=('Net Amt', 'size')).reset_index().sort_values('Total_Amount', ascending=False).head(20)
        st.subheader('Country Exposure Summary')
        render_table_with_options(country_summary, key_prefix='vrm_summary_country')
