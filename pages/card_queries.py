import streamlit as st
from utils import render_page_header, render_download_button, render_table_with_options
from charts import plot_bar


def render_card_queries_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('Card Queries', 'Card and reload product review for suspicious or high-value activity.', df=filtered_df, download_key='download_button_card_queries')

    card_data = filtered_df[filtered_df['Product'].astype(str).str.contains('CARD|RELOAD|KIT', case=False, na=False)] if 'Product' in filtered_df.columns else filtered_df.iloc[0:0]

    if card_data.empty:
        st.info('No card or reload product transactions found in the current selection.')
        return

    summary = card_data.groupby('Product').agg(Total_Amount=('Net Amt', 'sum'), Count=('Net Amt', 'size')).reset_index().sort_values('Total_Amount', ascending=False)
    st.plotly_chart(plot_bar(summary.head(20), 'Product', 'Total_Amount', 'Card/Reload Product Exposure', orientation='h'), use_container_width=True)
    render_table_with_options(card_data.sort_values('Net Amt', ascending=False), key_prefix='card_queries')
