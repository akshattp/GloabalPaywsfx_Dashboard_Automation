import streamlit as st
from utils import render_page_header, render_download_button, render_table_with_options


def render_stock_verification_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('Stock Verification', 'Stock verification page for inventory-related transactions and exposure.', df=filtered_df, download_key='download_button_stock_verification')

    stock_columns = [col for col in filtered_df.columns if 'Stock' in col or 'Inventory' in col]
    if not stock_columns:
        st.info('No stock or inventory fields were present in the loaded dataset.')
        return

    st.subheader('Stock / Inventory Fields Detected')
    st.write(stock_columns)

    stock_summary = filtered_df.groupby(stock_columns).agg(Total_Amount=('Net Amt', 'sum')).reset_index().sort_values('Total_Amount', ascending=False)
    render_table_with_options(stock_summary, key_prefix='stock_summary')
