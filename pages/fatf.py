import streamlit as st
import pandas as pd
from charts import plot_bar, plot_donut, plot_trend, plot_branch_comparison
from utils import human_readable_amount, detect_fatf_records, render_page_header, render_download_button, render_kpi_grid, render_table_with_options


def _get_flagged_transactions(df: pd.DataFrame, ofac_file=None):
    if ofac_file:
        try:
            ofac_df = pd.read_excel(ofac_file, sheet_name='UPDATED FILE')
            ofac_mapping = ofac_df[['COUNTRY', 'Segment']].copy()
            ofac_mapping.rename(columns={'Segment': 'OFAC_FATF_Segment'}, inplace=True)
            ofac_mapping['COUNTRY'] = ofac_mapping['COUNTRY'].astype(str).str.strip().str.upper()
            ofac_mapping.drop_duplicates(subset=['COUNTRY'], inplace=True)

            work_df = df.copy()
            if 'Visiting Country' in work_df.columns:
                work_df['Visiting Country_upper'] = work_df['Visiting Country'].astype(str).str.strip().str.upper()
                enriched = pd.merge(work_df, ofac_mapping, left_on='Visiting Country_upper', right_on='COUNTRY', how='left')
                enriched['FATF / OFAC Flag'] = enriched['OFAC_FATF_Segment'].notna() & (enriched['OFAC_FATF_Segment'] != 'NOT FLAGGED')
                return enriched[enriched['FATF / OFAC Flag']]
        except Exception as e:
            st.error(f"Error reading OFAC file: {e}")
            
    return detect_fatf_records(df)

def _get_branch_seg_summary(flagged: pd.DataFrame):
    branch_seg = flagged.groupby(['Branch Name', 'Segments']).agg(Count=('Net Amt', 'size')).reset_index()
    return branch_seg.sort_values('Count', ascending=False)

def _get_country_seg_summary(flagged: pd.DataFrame):
    country_seg = flagged.groupby(['Visiting Country', 'Segments']).agg(Count=('Net Amt', 'size')).reset_index()
    return country_seg.sort_values('Count', ascending=False)

def _get_purpose_counts(flagged: pd.DataFrame):
    purpose_data = flagged[flagged['Purpose'].notna() & (flagged['Purpose'] != '')]
    return purpose_data.groupby('Purpose').agg(Total_Amount=('Net Amt', 'sum')).reset_index()

def _get_fatf_trend(flagged: pd.DataFrame):
    return flagged.groupby('Date').agg(Total_Amount=('Net Amt', 'sum')).reset_index()

def render_fatf_page(filtered_df: pd.DataFrame, risk_df=None, risk_flags=None):
    render_page_header('FATF', 'Analyze FATF / OFAC exposures, high-risk geographies and flagged transactions.', df=filtered_df, download_key='download_button_fatf')

    st.markdown('### FATF/OFAC List Integration')
    col_ofac, _ = st.columns([1, 1])
    with col_ofac:
        ofac_file = st.file_uploader("Upload OFAC_FATF COUNTRY UPDATED.xlsx", type=['xlsx', 'xls'], key='ofac_uploader_widget_fatf')
        if ofac_file is not None:
            st.session_state['shared_ofac_file'] = ofac_file.getvalue()
            st.session_state['shared_ofac_filename'] = ofac_file.name
        
        if ofac_file is None and 'shared_ofac_file' in st.session_state:
            import io
            ofac_file = io.BytesIO(st.session_state['shared_ofac_file'])
            ofac_file.name = st.session_state['shared_ofac_filename']
            st.success(f"Using shared file: {ofac_file.name}")
        
    if not ofac_file:
        st.info("Please upload the **OFAC_FATF COUNTRY UPDATED.xlsx** file to enrich and view flagged transactions.")
        return

    flagged = _get_flagged_transactions(filtered_df, ofac_file=ofac_file)

    # New KPIs: Contribution % and Contribution Amount %
    total_count = len(filtered_df)
    total_amount = filtered_df['Net Amt'].sum(min_count=1)
    contrib_pct = (len(flagged) / total_count * 100) if total_count > 0 else 0
    contrib_amt_pct = (flagged['Net Amt'].sum(min_count=1) / total_amount * 100) if total_amount > 0 else 0
    render_kpi_grid([
        ('Flagged Transactions', len(flagged)),
        ('Flagged Amount', human_readable_amount(flagged['Net Amt'].sum(min_count=1))),
        ('Contribution %', f'{contrib_pct:.1f}%'),
        ('Contribution Amount %', f'{contrib_amt_pct:.1f}%'),
    ])

    if flagged.empty:
        st.info('No FATF/OFAC flagged transactions were detected under current filters.')
        return

    # Grouped bar: Branch vs Segments
    if 'Branch Name' in flagged.columns and 'Segments' in flagged.columns:
        branch_seg = _get_branch_seg_summary(flagged)
        import plotly.express as px
        fig_branch_seg = px.bar(
            branch_seg,
            x='Branch Name',
            y='Count',
            color='Segments',
            title='Flagged Branch Level by Segments',
            barmode='group',
            category_orders={'Branch Name': branch_seg['Branch Name'].unique()[::-1]}
        )
        fig_branch_seg.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig_branch_seg, use_container_width=True)

    # Grouped bar: Visiting Country vs Segments
    if 'Visiting Country' in flagged.columns and 'Segments' in flagged.columns:
        country_seg = _get_country_seg_summary(flagged)
        fig_country_seg = px.bar(
            country_seg,
            x='Visiting Country',
            y='Count',
            color='Segments',
            title='Flagged Visiting Country by Segments',
            barmode='group',
            category_orders={'Visiting Country': country_seg['Visiting Country'].unique()[::-1]}
        )
        fig_country_seg.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig_country_seg, use_container_width=True)

    # Pie chart: all valid purposes (no grouping)
    if 'Purpose' in flagged.columns:
        purpose_counts = _get_purpose_counts(flagged)
        import plotly.express as px
        fig_purpose = px.pie(
            purpose_counts,
            names='Purpose',
            values='Total_Amount',
            title='Flagged Purpose Mix'
        )
        fig_purpose.update_traces(textinfo='percent+label', pull=[0.05]*len(purpose_counts))
        st.plotly_chart(fig_purpose, use_container_width=True)

    # Trend chart
    if 'Date' in flagged.columns and not flagged['Date'].isna().all():
        trend_df = _get_fatf_trend(flagged)
        st.plotly_chart(plot_trend(trend_df, 'Date', 'Total_Amount', 'Flagged Transaction Trend'), use_container_width=True)



    st.markdown('### Flagged Transactions')
    render_table_with_options(flagged.sort_values('Net Amt', ascending=False), key_prefix='fatf_flagged')
