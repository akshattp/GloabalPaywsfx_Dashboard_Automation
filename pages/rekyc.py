import streamlit as st
from utils import render_page_header, render_download_button, render_table_with_options
from charts import plot_bar


def render_rekyc_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('ReKYC', 'Re-KYC review of referrals, segments and customer remediation activity.', df=filtered_df, download_key='download_button_rekyc')

    if 'Referred By' not in filtered_df.columns and 'Segments' not in filtered_df.columns:
        st.warning('Referred By or Segments are required for ReKYC analysis.')
        return

    if 'Referred By' in filtered_df.columns:
        referred_summary = filtered_df.groupby('Referred By').agg(Total_Amount=('Net Amt', 'sum'), Count=('Net Amt', 'size')).reset_index().sort_values('Total_Amount', ascending=False).head(20)
        st.subheader('Referred By Summary')
        st.plotly_chart(plot_bar(referred_summary, 'Referred By', 'Total_Amount', 'Referral Exposure', orientation='h'), use_container_width=True)
        render_table_with_options(referred_summary, key_prefix='rekyc_referred')

    if 'Segments' in filtered_df.columns:
        segment_summary = filtered_df.groupby('Segments').agg(Total_Amount=('Net Amt', 'sum'), Count=('Net Amt', 'size')).reset_index().sort_values('Total_Amount', ascending=False).head(20)
        st.subheader('Segments Summary')
        st.plotly_chart(plot_bar(segment_summary, 'Segments', 'Total_Amount', 'Segment Exposure', orientation='h'), use_container_width=True)
        render_table_with_options(segment_summary, key_prefix='rekyc_segments')
