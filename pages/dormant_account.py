import streamlit as st
from utils import human_readable_amount, render_page_header, render_download_button, render_kpi_grid, render_table_with_options


def render_dormant_account_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('Dormant Account', 'Detect potential dormant account transactions and zero-balance activity.', df=filtered_df, download_key='download_button_dormant_account')

    if 'Balance' not in filtered_df.columns:
        st.warning('Balance field is required for dormant account analysis.')
        return

    dormant = filtered_df[filtered_df['Balance'].fillna(0) == 0]
    render_kpi_grid([
        ('Dormant Records', len(dormant)),
        ('Dormant Amount', human_readable_amount(dormant['Net Amt'].sum(min_count=1))),
    ])

    if dormant.empty:
        st.info('No dormant-account transactions were detected.')
        return

    render_table_with_options(dormant.sort_values('Date', ascending=False), key_prefix='dormant_transactions')
    if 'Branch Name' in dormant.columns:
        branch_summary = dormant.groupby('Branch Name').agg(Total_Amount=('Net Amt', 'sum'), Count=('Net Amt', 'size')).reset_index().sort_values('Total_Amount', ascending=False)
        st.subheader('Branch Dormant Exposure')
        render_table_with_options(branch_summary, key_prefix='dormant_branch_summary')
