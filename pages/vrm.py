import streamlit as st
from charts import plot_bar
from utils import human_readable_amount, render_page_header, render_download_button, render_kpi_grid, render_table_with_options


def render_vrm_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('VRM', 'Visa Risk Management review of visiting country and traveller exposures.', df=filtered_df, download_key='download_button_vrm')

    if 'Visiting Country' not in filtered_df.columns:
        st.warning('Visiting Country field is required for VRM analysis.')
        return

    country_summary = filtered_df.groupby('Visiting Country').agg(Total_Amount=('Net Amt', 'sum'), Count=('Net Amt', 'size')).reset_index().sort_values('Total_Amount', ascending=False)
    render_kpi_grid([
        ('Countries', len(country_summary)),
        ('Total VRM Amount', human_readable_amount(country_summary['Total_Amount'].sum(min_count=1))),
    ])

    st.plotly_chart(plot_bar(country_summary.head(20), 'Visiting Country', 'Total_Amount', 'Visiting Country Exposure', orientation='h'), use_container_width=True)
    render_table_with_options(country_summary, key_prefix='vrm_country_summary')
