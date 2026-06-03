import pandas as pd
import streamlit as st
import plotly.express as px
import time
from datetime import datetime

from charts.theme import apply_enterprise_chart_style
from utils import (
    render_page_header,
    render_download_button,
    render_kpi_grid,
    render_table_with_options,
    human_readable_amount,
    detect_fatf_records
)


def _safe_sorted_unique(series):
    """
    Safely sort unique values from a Series, handling mixed types and NaN.
    Filters out NaN/None, converts to string, and sorts.
    """
    try:
        unique_vals = series.dropna().astype(str).unique()
        return sorted(list(unique_vals))
    except Exception:
        return []


def _risk_category_label(values):
    cleaned = [str(value) for value in values.dropna().unique() if str(value).strip()]
    return ', '.join(cleaned[:3]) if cleaned else 'N/A'


def _summarize_cases(df: pd.DataFrame, group_col: str, amount_col: str = None):
    work = df.copy()
    work['_group_value'] = work[group_col].astype('object').where(work[group_col].notna(), 'Unknown').astype(str)
    work['_case_count'] = 1

    aggregations = {'Count': ('_case_count', 'sum')}
    if amount_col and amount_col in work.columns:
        aggregations.update({
            'Total Amount': (amount_col, 'sum'),
            'Average Amount': (amount_col, 'mean'),
            'Max Amount': (amount_col, 'max'),
        })

    summary = work.groupby('_group_value').agg(**aggregations).reset_index()
    summary = summary.rename(columns={'_group_value': group_col})

    if 'Risk  Category' in work.columns:
        risk_summary = work.groupby('_group_value')['Risk  Category'].apply(_risk_category_label).reset_index()
        risk_summary = risk_summary.rename(columns={'_group_value': group_col, 'Risk  Category': 'Risk Category'})
        summary = summary.merge(risk_summary, on=group_col, how='left')
    else:
        summary['Risk Category'] = 'N/A'

    for column in ['Total Amount', 'Average Amount', 'Max Amount']:
        if column not in summary.columns:
            summary[column] = 0

    return summary.sort_values('Count', ascending=False)


def _apply_count_bar_style(fig):
    fig.update_traces(textposition='outside', cliponaxis=False)
    fig.update_layout(height=300, showlegend=False, yaxis_title='Count of Cases / Transactions')
    return fig


def _render_count_bar(summary: pd.DataFrame, x_col: str, title: str):
    fig = px.bar(
        summary,
        x=x_col,
        y='Count',
        text='Count',
        title=title,
        labels={x_col: x_col, 'Count': 'Count of Cases / Transactions'},
        hover_data={
            'Count': True,
            'Total Amount': ':,.2f',
            'Average Amount': ':,.2f',
            'Max Amount': ':,.2f',
            'Risk Category': True,
        },
    )
    return apply_enterprise_chart_style(_apply_count_bar_style(fig))


def _render_count_pie(summary: pd.DataFrame, names_col: str, title: str):
    fig = px.pie(
        summary,
        values='Count',
        names=names_col,
        title=title,
        hole=0.35,
        custom_data=['Total Amount', 'Average Amount', 'Max Amount', 'Risk Category'],
    )
    fig.update_traces(
        hovertemplate=(
            f'{names_col}: %{{label}}<br>'
            'Count: %{value}<br>'
            'Percentage: %{percent}<br>'
            'Total Amount: %{customdata[0]:,.2f}<br>'
            'Average Amount: %{customdata[1]:,.2f}<br>'
            'Max Amount: %{customdata[2]:,.2f}<br>'
            'Risk Category: %{customdata[3]}<extra></extra>'
        )
    )
    fig.update_layout(height=300)
    return apply_enterprise_chart_style(fig)


def _render_investigation_table(df: pd.DataFrame, key_prefix: str):
    table_df = df.copy()

    csv = table_df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label='Download investigation records',
        data=csv,
        file_name=f'{key_prefix}.csv',
        mime='text/csv',
        key=f'{key_prefix}__download',
    )
    display_df = table_df.head(1000)
    render_table_with_options(display_df, key_prefix=key_prefix)


# ============================================================================
# RULE 1: HIGH VALUE TRANSACTION
# ============================================================================

def _detect_high_value_transactions(df: pd.DataFrame):
    """
    Detect high-value transactions (EQV USD > 25000).
    Also detect potential structuring (20000-24999).
    Returns: (high_value_df, structuring_df, summary_dict)
    """
    start = time.perf_counter()

    empty_summary = {
        'high_value_count': 0,
        'high_value_amount': 0,
        'structuring_count': 0,
        'structuring_amount': 0,
        'highest_transaction': 0,
    }

    if 'EQV USD' not in df.columns:
        return (pd.DataFrame(), pd.DataFrame(), empty_summary)

    df = df.copy()
    high_value = df[df['EQV USD'] > 25000]
    structuring = df[(df['EQV USD'] >= 20000) & (df['EQV USD'] <= 25000)]

    summary = {
        'high_value_count': len(high_value),
        'high_value_amount': high_value['EQV USD'].sum() if not high_value.empty else 0,
        'structuring_count': len(structuring),
        'structuring_amount': structuring['EQV USD'].sum() if not structuring.empty else 0,
        'highest_transaction': high_value['EQV USD'].max() if not high_value.empty else 0,
    }
    
    result = (high_value, structuring, summary)
    print(f"Rule 1 Time: {round(time.perf_counter() - start, 2)}s")
    return result


def _render_high_value_rule(df: pd.DataFrame, high_value_df, structuring_df, summary):
    """Render the High Value Transaction rule card."""

    # Local Filters
    with st.expander('🔍 Filters', expanded=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            selected_branches = st.multiselect(
                'Branch',
                options=_safe_sorted_unique(df['Branch Name']) if 'Branch Name' in df.columns else [],
                default=None,
                key='hv_branch_filter',
            )
        with col2:
            selected_countries = st.multiselect(
                'Visiting Country',
                options=_safe_sorted_unique(df['Visiting Country']) if 'Visiting Country' in df.columns else [],
                default=None,
                key='hv_country_filter',
            )
        with col3:
            date_range = st.date_input(
                'Date Range',
                value=(df['Date'].min().date() if pd.notna(df['Date'].min()) else datetime.now().date(),
                       df['Date'].max().date() if pd.notna(df['Date'].max()) else datetime.now().date()),
                key='hv_date_range',
            )

        # Apply filters to high_value_df
        if selected_branches:
            high_value_df = high_value_df[high_value_df['Branch Name'].isin(selected_branches)]
        if selected_countries:
            high_value_df = high_value_df[high_value_df['Visiting Country'].isin(selected_countries)]
        if len(date_range) == 2:
            high_value_df = high_value_df[
                (high_value_df['Date'].dt.date >= date_range[0]) &
                (high_value_df['Date'].dt.date <= date_range[1])
            ]

    # Render KPIs
    render_kpi_grid([
        ('High Value Count', len(high_value_df)),
        ('Total Amount', human_readable_amount(high_value_df['EQV USD'].sum() if not high_value_df.empty else 0)),
        ('Structuring Alerts', len(structuring_df)),
        ('Highest Transaction', human_readable_amount(high_value_df['EQV USD'].max() if not high_value_df.empty else 0)),
    ])

    # Charts
    if not high_value_df.empty:
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            # Distribution by amount ranges
            bins = [0, 10000, 25000, 50000, 100000, float('inf')]
            labels = ['<10K', '10K-25K', '25K-50K', '50K-100K', '>100K']
            df_dist = high_value_df.copy()
            df_dist['amount_bin'] = pd.cut(df_dist['EQV USD'], bins=bins, labels=labels)
            dist = _summarize_cases(df_dist, 'amount_bin', 'EQV USD').sort_values('amount_bin')
            print("Rows rendered (chart High-Value Case Distribution):", len(dist))
            if len(dist) <= 1000:
                fig = _render_count_bar(dist, 'amount_bin', 'High-Value Case Distribution')
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.warning("Chart disabled (exceeds 1000 points)")

        with chart_col2:
            # Branch concentration
            if 'Branch Name' in high_value_df.columns:
                branch_exposure = _summarize_cases(high_value_df, 'Branch Name', 'EQV USD').head(10)
                print("Rows rendered (chart Top 10 Branches):", len(branch_exposure))
                if len(branch_exposure) <= 1000:
                    fig = _render_count_bar(branch_exposure, 'Branch Name', 'Top 10 Branches by High-Value Case Count')
                    st.plotly_chart(fig, use_container_width=True)

    # Country concentration
    if not high_value_df.empty and 'Visiting Country' in high_value_df.columns:
        country_exposure = _summarize_cases(high_value_df, 'Visiting Country', 'EQV USD').head(10)
        print("Rows rendered (chart Country Case Concentration):", len(country_exposure))
        if len(country_exposure) <= 1000:
            fig = _render_count_pie(country_exposure, 'Visiting Country', 'Country Case Concentration (Top 10)')
            st.plotly_chart(fig, use_container_width=True)

    # Transaction Table
    if not high_value_df.empty:
        st.subheader('Suspicious High-Value Transactions')
        _render_investigation_table(high_value_df, key_prefix='hv_transactions')
    else:
        st.info('No high-value transactions detected for the selected filters.')


# ============================================================================
# RULE 2: FATF / OFAC FLAGGED
# ============================================================================

def _detect_fatf_ofac(df: pd.DataFrame, ofac_file=None):
    """Detect FATF/OFAC flagged transactions."""
    empty_summary = {
        'flagged_count': 0,
        'flagged_amount': 0,
        'affected_branches': 0,
        'affected_countries': 0,
    }

    if not ofac_file:
        return (pd.DataFrame(), empty_summary)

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
            # For compatibility with filters, also add 'OFAC _ FATF'
            enriched['OFAC _ FATF'] = enriched['OFAC_FATF_Segment'].fillna('NOT FLAGGED')
            flagged = enriched[enriched['FATF / OFAC Flag']]
        else:
            flagged = pd.DataFrame()
    except Exception as e:
        import streamlit as st
        st.error(f"Error reading OFAC file: {e}")
        return (pd.DataFrame(), empty_summary)
    
    summary = {
        'flagged_count': len(flagged),
        'flagged_amount': flagged['Net Amt'].sum() if not flagged.empty else 0,
        'affected_branches': flagged['Branch Name'].nunique() if 'Branch Name' in flagged.columns else 0,
        'affected_countries': flagged['Visiting Country'].nunique() if 'Visiting Country' in flagged.columns else 0,
    }
    return (flagged, summary)


def _render_fatf_ofac_rule(df: pd.DataFrame, flagged_df, summary):
    """Render the FATF/OFAC rule card."""

    # Local Filters
    with st.expander('🔍 Filters', expanded=True):
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            selected_fatf_type = st.multiselect(
                'OFAC / FATF Type',
                options=_safe_sorted_unique(
                    flagged_df['OFAC _ FATF']
                ) if 'OFAC _ FATF' in flagged_df.columns else [],
                default=None,
                key='fatf_type_filter',
            )
        with col2:
            selected_branches = st.multiselect(
                'Branch',
                options=_safe_sorted_unique(df['Branch Name']) if 'Branch Name' in df.columns else [],
                default=None,
                key='fatf_branch_filter',
            )
        with col3:
            selected_countries = st.multiselect(
                'Country',
                options=_safe_sorted_unique(df['Visiting Country']) if 'Visiting Country' in df.columns else [],
                default=None,
                key='fatf_country_filter',
            )
        with col4:
            date_range = st.date_input(
                'Date Range',
                value=(df['Date'].min().date() if pd.notna(df['Date'].min()) else datetime.now().date(),
                       df['Date'].max().date() if pd.notna(df['Date'].max()) else datetime.now().date()),
                key='fatf_date_range',
            )

        if selected_fatf_type:
            flagged_df = flagged_df[flagged_df['OFAC _ FATF'].isin(selected_fatf_type)]
        if selected_branches:
            flagged_df = flagged_df[flagged_df['Branch Name'].isin(selected_branches)]
        if selected_countries:
            flagged_df = flagged_df[flagged_df['Visiting Country'].isin(selected_countries)]
        if len(date_range) == 2:
            flagged_df = flagged_df[
                (flagged_df['Date'].dt.date >= date_range[0]) &
                (flagged_df['Date'].dt.date <= date_range[1])
            ]

    # KPIs
    render_kpi_grid([
        ('Flagged Transaction Count', len(flagged_df)),
        ('Total Flagged Amount', human_readable_amount(flagged_df['Net Amt'].sum() if not flagged_df.empty else 0)),
        ('Affected Branches', summary['affected_branches']),
        ('Affected Countries', summary['affected_countries']),
    ])

    # Charts
    if not flagged_df.empty:
        chart_col2, chart_col3 = st.columns(2)

        with chart_col2:
            # Branch concentration
            if 'Branch Name' in flagged_df.columns:
                branch_exp = _summarize_cases(flagged_df, 'Branch Name', 'Net Amt').head(10)
                print("Rows rendered (chart Branch Alert Count):", len(branch_exp))
                if len(branch_exp) <= 1000:
                    fig = _render_count_bar(branch_exp, 'Branch Name', 'Branch Alert Count')
                    st.plotly_chart(fig, use_container_width=True)

        with chart_col3:
            # Country concentration
            if 'Visiting Country' in flagged_df.columns:
                country_exp = _summarize_cases(flagged_df, 'Visiting Country', 'Net Amt').head(10)
                print("Rows rendered (chart Country Alert Concentration):", len(country_exp))
                if len(country_exp) <= 1000:
                    fig = _render_count_pie(country_exp, 'Visiting Country', 'Country Alert Concentration (Top 10)')
                    st.plotly_chart(fig, use_container_width=True)

    # Transaction Table
    if not flagged_df.empty:
        st.subheader('FATF / OFAC Flagged Transactions')
        _render_investigation_table(flagged_df, key_prefix='fatf_transactions')
    else:
        st.info('No FATF/OFAC flagged transactions detected for the selected filters.')


# ============================================================================
# RULE 3: MULTIPLE TOUR OPERATORS TO SAME BENEFICIARY
# ============================================================================

def _detect_multiple_operators_same_beneficiary(df: pd.DataFrame):
    """
    Detect multiple tour operators sending to the same beneficiary.
    Filters for Segments == 'TOUR OPERATOR'.
    """
    start = time.perf_counter()

    empty_summary = {
        'suspicious_beneficiary_count': 0,
        'flagged_txn_count': 0,
        'flagged_amount': 0,
    }

    benef_col = 'Beneficiary Type Load or Reload'
    if 'Segments' not in df.columns or benef_col not in df.columns or 'Party Code' not in df.columns or 'Corporate' not in df.columns:
        return (pd.DataFrame(), empty_summary)

    df = df.copy()
    tour_op = df[df['Segments'] == 'TOUR OPERATOR'].copy()

    if tour_op.empty:
        return (pd.DataFrame(), empty_summary)

    # Group by beneficiary and count unique operators + transaction count

    grp = tour_op.groupby(benef_col).agg(
        unique_operators=('Corporate', 'nunique'),
        txn_count=('Corporate', 'size'),
        total_amount=('Net Amt', 'sum'),
    ).reset_index()

    # Flag where multiple operators and >=5 transactions
    suspicious_beneficiaries = grp[(grp['unique_operators'] >= 2) & (grp['txn_count'] >= 5)][benef_col].tolist()
    flagged = tour_op[tour_op[benef_col].isin(suspicious_beneficiaries)]

    summary = {
        'suspicious_beneficiary_count': len(suspicious_beneficiaries),
        'flagged_txn_count': len(flagged),
        'flagged_amount': flagged['Net Amt'].sum() if not flagged.empty else 0,
    }
    
    result = (flagged, summary)
    print(f"Rule 3 Time: {round(time.perf_counter() - start, 2)}s")
    return result


def _render_multiple_operators_rule(df: pd.DataFrame, flagged_df, summary):
    """Render the Multiple Operators to Same Beneficiary rule card."""

    # Local Filters
    with st.expander('🔍 Filters', expanded=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            selected_operators = st.multiselect(
                'Operator',
                options=_safe_sorted_unique(flagged_df['Corporate']) if not flagged_df.empty and 'Corporate' in flagged_df.columns else [],
                default=None,
                key='mult_op_operator_filter',
            )
        with col2:
            selected_beneficiaries = st.multiselect(
                'Beneficiary',
                options=_safe_sorted_unique(flagged_df['Beneficiary Type Load or Reload']) if not flagged_df.empty and 'Beneficiary Type Load or Reload' in flagged_df.columns else [],
                default=None,
                key='mult_op_beneficiary_filter',
            )
        with col3:
            date_range = st.date_input(
                'Date Range',
                value=(df['Date'].min().date() if pd.notna(df['Date'].min()) else datetime.now().date(),
                       df['Date'].max().date() if pd.notna(df['Date'].max()) else datetime.now().date()),
                key='mult_op_date_range',
            )

        if selected_operators and not flagged_df.empty:
            flagged_df = flagged_df[flagged_df['Corporate'].isin(selected_operators)]
        if selected_beneficiaries and not flagged_df.empty:
            flagged_df = flagged_df[flagged_df['Beneficiary Type Load or Reload'].isin(selected_beneficiaries)]
        if len(date_range) == 2 and not flagged_df.empty:
            flagged_df = flagged_df[
                (flagged_df['Date'].dt.date >= date_range[0]) &
                (flagged_df['Date'].dt.date <= date_range[1])
            ]

    # KPIs
    render_kpi_grid([
        ('Suspicious Beneficiary Count', summary['suspicious_beneficiary_count']),
        ('Flagged Transactions', len(flagged_df)),
        ('Total Exposure', human_readable_amount(flagged_df['Net Amt'].sum() if not flagged_df.empty else 0)),
        ('Unique Operators Involved', flagged_df['Party Code'].nunique() if not flagged_df.empty and 'Party Code' in flagged_df.columns else 0),
    ])

    # Charts
    if not flagged_df.empty:
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            # Beneficiary concentration
            if 'Beneficiary Type Load or Reload' in flagged_df.columns:
                benef_conc = _summarize_cases(flagged_df, 'Beneficiary Type Load or Reload', 'Net Amt').head(10)
                print("Rows rendered (chart Top 10 Beneficiaries):", len(benef_conc))
                if len(benef_conc) <= 1000:
                    fig = _render_count_bar(benef_conc, 'Beneficiary Type Load or Reload', 'Top 10 Beneficiaries by Suspicious Case Count')
                    st.plotly_chart(fig, use_container_width=True)

        with chart_col2:
            # Operator involvement
            if 'Corporate' in flagged_df.columns:
                op_conc = _summarize_cases(flagged_df, 'Corporate', 'Net Amt').head(10)
                print("Rows rendered (chart Top 10 Operators):", len(op_conc))
                if len(op_conc) <= 1000:
                    fig = _render_count_bar(op_conc, 'Corporate', 'Top 10 Operators by Suspicious Case Count')
                    st.plotly_chart(fig, use_container_width=True)

    # Transaction Table
    if not flagged_df.empty:
        st.subheader('Suspicious Transactions')
        _render_investigation_table(flagged_df, key_prefix='mult_op_transactions')
    else:
        st.info('No suspicious transactions detected for the selected filters.')


# ============================================================================
# RULE 4: HIGH-FREQUENCY REMITTANCES TO SINGLE BENEFICIARY BY ONE OPERATOR
# ============================================================================

def _detect_high_frequency_remittances(df: pd.DataFrame):
    """
    Detect same operator sending >=5 remittances to same beneficiary.
    Filters for Segments == 'TOUR OPERATOR'.
    """
    start = time.perf_counter()

    empty_summary = {
        'repeat_pair_count': 0,
        'flagged_txn_count': 0,
        'flagged_amount': 0,
    }

    benef_col = 'Beneficiary Type Load or Reload'
    if 'Segments' not in df.columns or benef_col not in df.columns or 'Party Code' not in df.columns or 'Corporate' not in df.columns:
        return (pd.DataFrame(), empty_summary)

    df = df.copy()
    tour_op = df[df['Segments'] == 'TOUR OPERATOR'].copy()

    if tour_op.empty:
        return (pd.DataFrame(), empty_summary)

    # Group by operator + beneficiary
    grp = tour_op.groupby(['Party Code', benef_col]).agg(
        txn_count=('Party Code', 'size'),
        total_amount=('Net Amt', 'sum'),
    ).reset_index()

    # Flag where transaction count >= 5
    suspicious_pairs = grp[grp['txn_count'] > 5][['Party Code', benef_col]]
    if suspicious_pairs.empty:
        return (pd.DataFrame(), empty_summary)

    # Filter flagged transactions
    flagged = tour_op.merge(
        suspicious_pairs,
        on=['Party Code', benef_col],
        how='inner'
    )

    summary = {
        'repeat_pair_count': len(suspicious_pairs),
        'flagged_txn_count': len(flagged),
        'flagged_amount': flagged['Net Amt'].sum() if not flagged.empty else 0,
    }
    
    result = (flagged, summary)
    print(f"Rule 4 Time: {round(time.perf_counter() - start, 2)}s")
    return result


def _render_high_frequency_rule(df: pd.DataFrame, flagged_df, summary):
    """Render the High-Frequency Remittances rule card."""

    # Local Filters
    with st.expander('🔍 Filters', expanded=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            selected_operators = st.multiselect(
                'Operator',
                options=_safe_sorted_unique(flagged_df['Corporate']) if not flagged_df.empty and 'Corporate' in flagged_df.columns else [],
                default=None,
                key='hf_operator_filter',
            )
        with col2:
            selected_beneficiaries = st.multiselect(
                'Beneficiary',
                options=_safe_sorted_unique(flagged_df['Beneficiary Type Load or Reload']) if not flagged_df.empty and 'Beneficiary Type Load or Reload' in flagged_df.columns else [],
                default=None,
                key='hf_beneficiary_filter',
            )
        with col3:
            date_range = st.date_input(
                'Date Range',
                value=(df['Date'].min().date() if pd.notna(df['Date'].min()) else datetime.now().date(),
                       df['Date'].max().date() if pd.notna(df['Date'].max()) else datetime.now().date()),
                key='hf_date_range',
            )

        if selected_operators and not flagged_df.empty:
            flagged_df = flagged_df[flagged_df['Corporate'].isin(selected_operators)]
        if selected_beneficiaries and not flagged_df.empty:
            flagged_df = flagged_df[flagged_df['Beneficiary Type Load or Reload'].isin(selected_beneficiaries)]
        if len(date_range) == 2 and not flagged_df.empty:
            flagged_df = flagged_df[
                (flagged_df['Date'].dt.date >= date_range[0]) &
                (flagged_df['Date'].dt.date <= date_range[1])
            ]

    # KPIs
    render_kpi_grid([
        ('Repeat Operator-Beneficiary Pairs', summary['repeat_pair_count']),
        ('Flagged Transactions', len(flagged_df)),
        ('Total Exposure', human_readable_amount(flagged_df['Net Amt'].sum() if not flagged_df.empty else 0)),
        ('Avg Txns per Pair', round(len(flagged_df) / summary['repeat_pair_count']) if summary['repeat_pair_count'] > 0 else 0),
    ])

    # Charts
    if not flagged_df.empty:
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            # Repeat transaction trend
            if 'Date' in flagged_df.columns:
                trend = flagged_df.groupby(flagged_df['Date'].dt.date)['Net Amt'].agg(['size', 'sum', 'mean', 'max']).reset_index()
                trend.columns = ['Date', 'Count', 'Total Amount', 'Average Amount', 'Max Amount']
                trend['Previous Count'] = trend['Count'].shift(1).fillna(0).astype(int)
                trend['Count Change'] = trend['Count'] - trend['Previous Count']
                print("Rows rendered (chart Repeat Transaction Trend):", len(trend))
                if len(trend) <= 1000:
                    fig = px.line(
                        trend,
                        x='Date',
                        y='Count',
                        title='Repeat Transaction Trend',
                        labels={'Date': 'Date', 'Count': 'Transaction Count'},
                        markers=True,
                        hover_data={
                            'Count': True,
                            'Total Amount': ':,.2f',
                            'Average Amount': ':,.2f',
                            'Max Amount': ':,.2f',
                            'Previous Count': True,
                            'Count Change': True,
                        },
                    )
                    fig.update_layout(height=300, showlegend=False)
                    st.plotly_chart(apply_enterprise_chart_style(fig), use_container_width=True)
                else:
                    st.warning("Chart disabled (exceeds 1000 points)")

        with chart_col2:
            # Operator concentration
            if 'Corporate' in flagged_df.columns:
                op_conc = _summarize_cases(flagged_df, 'Corporate', 'Net Amt').head(10)
                print("Rows rendered (chart Top 10 Operators Repeat Case):", len(op_conc))
                if len(op_conc) <= 1000:
                    fig = _render_count_bar(op_conc, 'Corporate', 'Top 10 Operators by Repeat Case Count')
                    st.plotly_chart(fig, use_container_width=True)

    # Transaction Table
    if not flagged_df.empty:
        st.subheader('High-Frequency Transactions')
        _render_investigation_table(flagged_df, key_prefix='hf_transactions')
    else:
        st.info('No high-frequency transactions detected for the selected filters.')


# ============================================================================
# MAIN PAGE RENDERER
# ============================================================================

def render_transaction_monitoring_page(filtered_df, risk_df, risk_flags):
    """Main transaction monitoring page with isolated AML rule cards."""
    render_page_header(
        'Transaction Monitoring',
        'AML Surveillance Console — Investigate isolated risk rules with independent datasets and controls.',
        df=filtered_df, download_key='download_button_transaction_monitoring'
    )

    if filtered_df is None or filtered_df.empty:
        st.warning('No transaction data available. Check filters and try again.')
        return

    ofac_file = None
    if 'shared_ofac_file' in st.session_state:
        import io
        ofac_file = io.BytesIO(st.session_state['shared_ofac_file'])
        ofac_file.name = st.session_state.get('shared_ofac_filename', 'OFAC_FATF COUNTRY UPDATED.xlsx')

    high_value_df, structuring_df, summary1 = _detect_high_value_transactions(filtered_df)
    fatf_df, summary2 = _detect_fatf_ofac(filtered_df, ofac_file)
    mult_op_df, summary3 = _detect_multiple_operators_same_beneficiary(filtered_df)
    high_freq_df, summary4 = _detect_high_frequency_remittances(filtered_df)

    st.markdown('### Transaction Monitoring Summary')
    summary_data = [
        {
            'Risk Name': 'High Value Transaction',
            'Description': 'Transactions exceeding USD 25,000 equivalent',
            'Count': str(len(high_value_df))
        },
        {
            'Risk Name': 'FATF / OFAC Match',
            'Description': 'Transactions involving FATF / OFAC flagged jurisdictions',
            'Count': str(len(fatf_df)) if ofac_file else 'N/A'
        },
        {
            'Risk Name': 'Multiple Tour Operators to Same Beneficiary',
            'Description': 'More than five different tour operators/remitters sending remittances to the same beneficiary',
            'Count': str(len(mult_op_df))
        },
        {
            'Risk Name': 'High Frequency Remittances to Same Beneficiary',
            'Description': 'Single tour operator/remitter sending more than five remittances to the same beneficiary',
            'Count': str(len(high_freq_df))
        }
    ]
    st.table(pd.DataFrame(summary_data))

    st.markdown(
        '''
        ### AML Risk Rules
        Each rule below is independently isolated with its own filters, KPIs, and transaction tables.
        One rule does NOT affect another. Investigate each rule separately.
        '''
    )

    with st.expander(f"HIGH VALUE TRANSACTION ({len(high_value_df):,})", expanded=False):
        st.markdown('Detect and monitor transactions exceeding $25,000 USD threshold.')
        _render_high_value_rule(filtered_df, high_value_df, structuring_df, summary1)

    fatf_count_str = f"{len(fatf_df):,}" if ofac_file else "N/A"
    with st.expander(f"FATF / OFAC FLAGGED TRANSACTIONS ({fatf_count_str})", expanded=False):
        st.markdown('Monitor transactions flagged for FATF/OFAC exposure or high-risk geography.')
        ofac_file_ui = st.file_uploader("Upload OFAC_FATF COUNTRY UPDATED.xlsx", type=['xlsx', 'xls'], key="tm_fatf_uploader_widget")
        if ofac_file_ui is not None:
            st.session_state['shared_ofac_file'] = ofac_file_ui.getvalue()
            st.session_state['shared_ofac_filename'] = ofac_file_ui.name
        
        if ofac_file_ui is None and 'shared_ofac_file' in st.session_state:
            import io
            ofac_file_ui = io.BytesIO(st.session_state['shared_ofac_file'])
            ofac_file_ui.name = st.session_state['shared_ofac_filename']
            st.success(f"Using shared file: {ofac_file_ui.name}")
            
        # Re-evaluate fatf_df if file just uploaded (since we evaluated it earlier with None or old state)
        if ofac_file_ui and not ofac_file:
            fatf_df, summary2 = _detect_fatf_ofac(filtered_df, ofac_file_ui)

        if not ofac_file_ui:
            st.warning("FATF / OFAC analysis unavailable. Please upload FATF reference file.")
        else:
            _render_fatf_ofac_rule(filtered_df, fatf_df, summary2)

    with st.expander(f"MULTIPLE TOUR OPERATORS/REMITTERS TO SAME BENEFICIARY ({len(mult_op_df):,})", expanded=False):
        st.markdown('Detect multiple operators sending remittances to the same beneficiary.')
        _render_multiple_operators_rule(filtered_df, mult_op_df, summary3)

    with st.expander(f"HIGH-FREQUENCY REMITTANCES TO SINGLE BENEFICIARY ({len(high_freq_df):,})", expanded=False):
        st.markdown('Detect single operator sending repeated remittances to same beneficiary.')
        _render_high_frequency_rule(filtered_df, high_freq_df, summary4)
