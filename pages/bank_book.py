import os
import io
import pandas as pd
import streamlit as st
import plotly.express as px
from charts import plot_donut, plot_bar
from charts.theme import apply_enterprise_chart_style
from utils import human_readable_amount, render_page_header, render_kpi_grid, render_table_with_options

def _get_col(df, possible_names, default=None):
    for name in possible_names:
        if name in df.columns:
            return name
    return default

def render_bank_book_page(filtered_df, risk_df=None, risk_flags=None):
    render_page_header('Bank Book Analysis', 'Transform the monthly Bank Book report into an interactive analysis dashboard.', download_key='download_button_bank_book')

    default_path = "/Users/akshat/Document/Coding Project/GloabalPaywsfx_Dashboard_Automation-main/CONSOLIDATE BANK BOOK.xlsx"
    sheet_name = 'Sheet1'
    
    st.markdown("### Data Source")
    st.info("Upload the CONSOLIDATE BANK BOOK workbook, or use the default provided file.")
    uploaded_file = st.file_uploader("Upload Bank Book Workbook", type=['xlsx', 'xls'], key="bank_book_uploader")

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

    # Identify dynamic column names
    col_receipt = _get_col(df, ['Receipt Amount', 'Receipt Amt', 'Amount', 'Credit'], 'Receipt Amount')
    col_cheque_transfer = _get_col(df, ['Cheque/Transfer', 'Cheque / Transfer'], 'Cheque/Transfer')
    col_cms = _get_col(df, ['CMS / NON CMS / HDFC - 14', 'CMS/NON CMS/HDFC-14', 'CMS / NON CMS / HDFC-14', 'Business Classification'], 'CMS / NON CMS / HDFC - 14')
    col_segment = _get_col(df, ['Segment'], 'Segment')
    col_party = _get_col(df, ['Party Name', 'Party'], 'Party Name')
    col_account = _get_col(df, ['Account Name', 'Account'], 'Account Name')
    col_date = _get_col(df, ['Date', 'Value Date', 'Txn Date'], 'Date')
    col_cheque_no = _get_col(df, ['Cheque No', 'Cheque Number', 'Chq No'], 'Cheque No')

    # Basic data cleaning
    if col_receipt in df.columns:
        df[col_receipt] = pd.to_numeric(df[col_receipt], errors='coerce').fillna(0)
    else:
        st.error(f"Could not find receipt amount column. Looked for 'Receipt Amount'.")
        return
        
    if col_date in df.columns:
        df[col_date] = pd.to_datetime(df[col_date], errors='coerce')

    # ---------------------------------------------------------
    # FILTERS
    # ---------------------------------------------------------
    st.markdown("### Global Filters")
    col1, col2, col3 = st.columns(3)
    with col1:
        account_options = ['All'] + sorted(df[col_account].dropna().astype(str).unique().tolist()) if col_account in df.columns else ['All']
        selected_account = st.selectbox("Account Name", account_options, key='bb_account_filter')
        
        party_options = ['All'] + sorted(df[col_party].dropna().astype(str).unique().tolist()) if col_party in df.columns else ['All']
        selected_party = st.selectbox("Party Name", party_options, key='bb_party_filter')
        
    with col2:
        segment_options = ['All'] + sorted(df[col_segment].dropna().astype(str).unique().tolist()) if col_segment in df.columns else ['All']
        selected_segment = st.selectbox("Segment", segment_options, key='bb_segment_filter')
        
        cms_options = ['All'] + sorted(df[col_cms].dropna().astype(str).unique().tolist()) if col_cms in df.columns else ['All']
        selected_cms = st.selectbox("CMS / NON CMS / HDFC", cms_options, key='bb_cms_filter')
        
    with col3:
        ct_options = ['All'] + sorted(df[col_cheque_transfer].dropna().astype(str).unique().tolist()) if col_cheque_transfer in df.columns else ['All']
        selected_ct = st.selectbox("Cheque/Transfer", ct_options, key='bb_ct_filter')
        
        if col_date in df.columns and not df[col_date].dropna().empty:
            min_date = df[col_date].min().date()
            max_date = df[col_date].max().date()
            date_range = st.date_input("Date Range", value=(min_date, max_date), key='bb_date_filter')
        else:
            date_range = None

    # Apply Filters
    bb_df = df.copy()
    if selected_account != 'All' and col_account in bb_df.columns:
        bb_df = bb_df[bb_df[col_account] == selected_account]
    if selected_party != 'All' and col_party in bb_df.columns:
        bb_df = bb_df[bb_df[col_party] == selected_party]
    if selected_segment != 'All' and col_segment in bb_df.columns:
        bb_df = bb_df[bb_df[col_segment] == selected_segment]
    if selected_cms != 'All' and col_cms in bb_df.columns:
        bb_df = bb_df[bb_df[col_cms] == selected_cms]
    if selected_ct != 'All' and col_cheque_transfer in bb_df.columns:
        bb_df = bb_df[bb_df[col_cheque_transfer] == selected_ct]
    if date_range is not None and len(date_range) == 2:
        bb_df = bb_df[(bb_df[col_date].dt.date >= date_range[0]) & (bb_df[col_date].dt.date <= date_range[1])]

    total_receipt_amount = bb_df[col_receipt].sum()
    total_txns = len(bb_df)
    
    st.markdown("---")

    # ---------------------------------------------------------
    # SECTION 1: EXECUTIVE SUMMARY KPIs
    # ---------------------------------------------------------
    st.header("1. Executive Summary")
    
    cheque_txns = len(bb_df[bb_df[col_cheque_transfer].astype(str).str.contains('cheque', case=False, na=False)]) if col_cheque_transfer in bb_df.columns else 0
    transfer_txns = len(bb_df[bb_df[col_cheque_transfer].astype(str).str.contains('transfer', case=False, na=False)]) if col_cheque_transfer in bb_df.columns else 0
    
    cms_amt = bb_df[bb_df[col_cms].astype(str).str.contains('CMS', case=False, na=False) & ~bb_df[col_cms].astype(str).str.contains('NON', case=False, na=False)][col_receipt].sum() if col_cms in bb_df.columns else 0
    non_cms_amt = bb_df[bb_df[col_cms].astype(str).str.contains('NON CMS', case=False, na=False)][col_receipt].sum() if col_cms in bb_df.columns else 0
    hdfc_amt = bb_df[bb_df[col_cms].astype(str).str.contains('HDFC', case=False, na=False)][col_receipt].sum() if col_cms in bb_df.columns else 0
    
    top_segment = bb_df.groupby(col_segment)[col_receipt].sum().idxmax() if (col_segment in bb_df.columns and not bb_df.empty) else "N/A"
    top_party = bb_df.groupby(col_party)[col_receipt].sum().idxmax() if (col_party in bb_df.columns and not bb_df.empty) else "N/A"
    largest_receipt = bb_df[col_receipt].max() if not bb_df.empty else 0

    render_kpi_grid([
        ('Total Transactions', f"{total_txns:,}"),
        ('Total Receipt Amount', f"₹{total_receipt_amount:,.2f}"),
        ('Cheque Transactions', f"{cheque_txns:,}"),
        ('Transfer Transactions', f"{transfer_txns:,}"),
    ])
    render_kpi_grid([
        ('CMS Amount', f"₹{cms_amt:,.2f}"),
        ('NON CMS Amount', f"₹{non_cms_amt:,.2f}"),
        ('HDFC Amount', f"₹{hdfc_amt:,.2f}"),
    ])
    render_kpi_grid([
        ('Top Segment', str(top_segment)),
        ('Top Party', str(top_party)),
        ('Largest Single Receipt', f"₹{largest_receipt:,.2f}"),
    ])

    st.markdown("---")

    # ---------------------------------------------------------
    # Helper for Tables
    # ---------------------------------------------------------
    def build_summary_table(df_group, group_col):
        if group_col not in bb_df.columns:
            st.warning(f"Column '{group_col}' missing.")
            return pd.DataFrame(), pd.DataFrame()
            
        summary = bb_df.groupby(group_col).agg(
            Count=(col_receipt, 'size'),
            ReceiptAmount=(col_receipt, 'sum')
        ).reset_index()
        summary.rename(columns={'ReceiptAmount': 'Receipt Amount'}, inplace=True)
        summary['Count %'] = (summary['Count'] / total_txns * 100).round(2) if total_txns > 0 else 0
        summary['Receipt Amount %'] = (summary['Receipt Amount'] / total_receipt_amount * 100).round(2) if total_receipt_amount > 0 else 0
        summary['Average Receipt'] = (summary['Receipt Amount'] / summary['Count']).round(2)
        summary = summary.sort_values('Receipt Amount', ascending=False)
        return summary
        
    def render_summary_section(summary_df, group_col, prefix):
        if summary_df.empty:
            return
        total_row = pd.DataFrame([{
            group_col: 'TOTAL',
            'Count': summary_df['Count'].sum(),
            'Receipt Amount': summary_df['Receipt Amount'].sum(),
            'Count %': 100.0,
            'Receipt Amount %': 100.0,
            'Average Receipt': round(summary_df['Receipt Amount'].sum() / summary_df['Count'].sum(), 2) if summary_df['Count'].sum() > 0 else 0
        }])
        table_with_total = pd.concat([summary_df, total_row], ignore_index=True)
        render_table_with_options(table_with_total, key_prefix=prefix)

    # ---------------------------------------------------------
    # SECTION 2: CHEQUE VS TRANSFER ANALYSIS
    # ---------------------------------------------------------
    st.header("2. Cheque vs Transfer Analysis")
    if col_cheque_transfer in bb_df.columns:
        ct_summary = build_summary_table(bb_df, col_cheque_transfer)
        render_summary_section(ct_summary, col_cheque_transfer, 'ct_summary')
        
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(plot_donut(ct_summary, col_cheque_transfer, 'Count', 'Cheque vs Transfer Count'), use_container_width=True)
        with c2:
            st.plotly_chart(plot_donut(ct_summary, col_cheque_transfer, 'Receipt Amount', 'Cheque vs Transfer Amount'), use_container_width=True)
            
        if col_segment in bb_df.columns:
            seg_ct = bb_df.groupby([col_cheque_transfer, col_segment])[col_receipt].sum().reset_index()
            fig_ct_seg = px.bar(seg_ct, x=col_cheque_transfer, y=col_receipt, color=col_segment, title='Segment Split within Cheque/Transfer', barmode='stack')
            st.plotly_chart(apply_enterprise_chart_style(fig_ct_seg), use_container_width=True)
    else:
        st.warning("Cheque/Transfer column missing.")
        
    st.markdown("---")

    # ---------------------------------------------------------
    # SECTION 3: CMS / NON CMS / HDFC ANALYSIS
    # ---------------------------------------------------------
    st.header("3. CMS / NON CMS / HDFC Analysis")
    if col_cms in bb_df.columns:
        cms_summary = build_summary_table(bb_df, col_cms)
        render_summary_section(cms_summary, col_cms, 'cms_summary')
        
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(plot_bar(cms_summary, col_cms, 'Receipt Amount', 'CMS Amount Comparison'), use_container_width=True)
            st.plotly_chart(plot_donut(cms_summary, col_cms, 'Receipt Amount', 'Contribution %'), use_container_width=True)
        with c2:
            st.plotly_chart(plot_bar(cms_summary, col_cms, 'Count', 'CMS Count Comparison'), use_container_width=True)
    else:
        st.warning("CMS classification column missing.")

    st.markdown("---")

    # ---------------------------------------------------------
    # SECTION 4: SEGMENT ANALYSIS
    # ---------------------------------------------------------
    st.header("4. Segment Analysis")
    if col_segment in bb_df.columns:
        seg_summary = build_summary_table(bb_df, col_segment)
        render_summary_section(seg_summary, col_segment, 'seg_summary')
        
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(plot_donut(seg_summary, col_segment, 'Receipt Amount', 'Segment Contribution %'), use_container_width=True)
        with c2:
            st.plotly_chart(plot_bar(seg_summary, col_segment, 'Receipt Amount', 'Segment Amount Distribution'), use_container_width=True)
            
        if col_date in bb_df.columns:
            seg_trend = bb_df.groupby([bb_df[col_date].dt.date, col_segment])[col_receipt].sum().reset_index()
            seg_trend.rename(columns={col_date: 'Date'}, inplace=True)
            fig_trend = px.line(seg_trend, x='Date', y=col_receipt, color=col_segment, title='Segment Trend')
            st.plotly_chart(apply_enterprise_chart_style(fig_trend), use_container_width=True)
    else:
        st.warning("Segment column missing.")

    st.markdown("---")

    # ---------------------------------------------------------
    # SECTION 5: ACCOUNT NAME VS SEGMENT ANALYSIS
    # ---------------------------------------------------------
    st.header("5. Account Name vs Segment Analysis")
    if col_account in bb_df.columns and col_segment in bb_df.columns and col_cms in bb_df.columns:
        
        def render_acc_seg_matrix(title, df_subset, prefix):
            st.markdown(f"#### {title}")
            if df_subset.empty:
                st.info("No data available.")
                return
            
            # Count Matrix
            count_matrix = pd.crosstab(df_subset[col_account], df_subset[col_segment], margins=True, margins_name='TOTAL')
            st.markdown("**Count Matrix**")
            render_table_with_options(count_matrix.reset_index(), key_prefix=f'{prefix}_count')
            
            # Amount Matrix
            amt_matrix = pd.crosstab(df_subset[col_account], df_subset[col_segment], values=df_subset[col_receipt], aggfunc='sum', margins=True, margins_name='TOTAL').fillna(0)
            st.markdown("**Receipt Amount Matrix**")
            render_table_with_options(amt_matrix.reset_index(), key_prefix=f'{prefix}_amt')
            
            # Charts
            acc_summary = df_subset.groupby(col_account).agg(Amount=(col_receipt, 'sum'), Count=(col_receipt, 'size')).reset_index()
            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(plot_bar(acc_summary.sort_values('Amount', ascending=False).head(10), col_account, 'Amount', 'Top Account Names by Receipt Amount', orientation='h'), use_container_width=True)
            with c2:
                st.plotly_chart(plot_bar(acc_summary.sort_values('Count', ascending=False).head(10), col_account, 'Count', 'Top Account Names by Count', orientation='h'), use_container_width=True)
                
            seg_mix = df_subset.groupby([col_account, col_segment])[col_receipt].sum().reset_index()
            fig_mix = px.bar(seg_mix, x=col_account, y=col_receipt, color=col_segment, title='Segment Mix by Account Name', barmode='stack')
            st.plotly_chart(apply_enterprise_chart_style(fig_mix), use_container_width=True)

        cms_df = bb_df[bb_df[col_cms].astype(str).str.contains('CMS', case=False, na=False) & ~bb_df[col_cms].astype(str).str.contains('NON', case=False, na=False)]
        non_cms_df = bb_df[bb_df[col_cms].astype(str).str.contains('NON CMS', case=False, na=False)]
        
        render_acc_seg_matrix("CMS", cms_df, "cms_matrix")
        st.markdown("<br>", unsafe_allow_html=True)
        render_acc_seg_matrix("NON CMS", non_cms_df, "non_cms_matrix")
    else:
        st.warning("Required columns for Account vs Segment analysis are missing.")

    st.markdown("---")

    # ---------------------------------------------------------
    # SECTION 6: PARTY CONCENTRATION ANALYSIS
    # ---------------------------------------------------------
    st.header("6. Party Concentration Analysis")
    if col_party in bb_df.columns:
        unique_parties = bb_df[col_party].nunique()
        party_summary = bb_df.groupby(col_party).agg(Amount=(col_receipt, 'sum'), Count=(col_receipt, 'size')).reset_index().sort_values('Amount', ascending=False)
        top_party_name = party_summary.iloc[0][col_party] if not party_summary.empty else "N/A"
        top_party_amt = party_summary.iloc[0]['Amount'] if not party_summary.empty else 0
        top_party_pct = (top_party_amt / total_receipt_amount * 100) if total_receipt_amount > 0 else 0
        
        render_kpi_grid([
            ('Unique Parties', f"{unique_parties:,}"),
            ('Top Party', str(top_party_name)),
            ('Top Party Amount', f"₹{top_party_amt:,.2f}"),
            ('Top Party %', f"{top_party_pct:.2f}%"),
        ])
        
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(plot_bar(party_summary.head(20), col_party, 'Amount', 'Top 20 Parties by Amount', orientation='h'), use_container_width=True)
        with c2:
            st.plotly_chart(plot_bar(party_summary.sort_values('Count', ascending=False).head(20), col_party, 'Count', 'Top 20 Parties by Count', orientation='h'), use_container_width=True)
            
        st.plotly_chart(plot_donut(party_summary.head(10), col_party, 'Amount', 'Party Concentration % (Top 10)'), use_container_width=True)
    else:
        st.warning("Party Name column missing.")

    st.markdown("---")

    # ---------------------------------------------------------
    # SECTION 7: EXCEPTION & INSIGHT ENGINE
    # ---------------------------------------------------------
    st.header("7. Exception & Insight Engine")
    st.info("Automated rules flagging concentration risks and data quality issues.")
    
    e1, e2 = st.columns(2)
    
    with e1:
        # Rule 1: High Concentration Party (>10%)
        if col_party in bb_df.columns and total_receipt_amount > 0:
            st.markdown("##### Rule 1: High Concentration Party (>10%)")
            party_pct = (bb_df.groupby(col_party)[col_receipt].sum() / total_receipt_amount * 100).reset_index()
            party_pct.rename(columns={col_receipt: 'Receipt Amount %'}, inplace=True)
            high_conc = party_pct[party_pct['Receipt Amount %'] > 10].sort_values('Receipt Amount %', ascending=False)
            if not high_conc.empty:
                st.dataframe(high_conc, hide_index=True)
            else:
                st.success("No party exceeds 10% concentration.")
                
        # Rule 3: Account Dependency (>25%)
        if col_account in bb_df.columns and total_receipt_amount > 0:
            st.markdown("##### Rule 3: Account Dependency (>25%)")
            acc_pct = (bb_df.groupby(col_account)[col_receipt].sum() / total_receipt_amount * 100).reset_index()
            acc_pct.rename(columns={col_receipt: 'Receipt Amount %'}, inplace=True)
            acc_dep = acc_pct[acc_pct['Receipt Amount %'] > 25].sort_values('Receipt Amount %', ascending=False)
            if not acc_dep.empty:
                st.dataframe(acc_dep, hide_index=True)
            else:
                st.success("No account exceeds 25% dependency.")
                
        # Rule 5: Cheque Concentration
        if col_party in bb_df.columns and col_cheque_transfer in bb_df.columns:
            st.markdown("##### Rule 5: Cheque Concentration")
            cheque_df = bb_df[bb_df[col_cheque_transfer].astype(str).str.contains('cheque', case=False, na=False)]
            chq_party = cheque_df.groupby(col_party)[col_receipt].sum().reset_index().sort_values(col_receipt, ascending=False).head(5)
            if not chq_party.empty:
                st.markdown("Top 5 Parties by Cheque Receipt Amount:")
                st.dataframe(chq_party, hide_index=True)
            else:
                st.success("No cheque transactions found.")

        # Rule 7: Duplicate Receipt Pattern
        if col_party in bb_df.columns:
            st.markdown("##### Rule 7: Duplicate Receipt Pattern")
            dups = bb_df[bb_df.duplicated([col_party, col_receipt], keep=False)]
            if not dups.empty:
                dup_summary = dups.groupby([col_party, col_receipt]).size().reset_index(name='Occurrences').sort_values('Occurrences', ascending=False).head(10)
                st.dataframe(dup_summary, hide_index=True)
            else:
                st.success("No duplicate patterns found.")

    with e2:
        # Rule 2: Single Large Receipt (Top 20)
        st.markdown("##### Rule 2: Top 20 Single Largest Receipts")
        display_cols = [c for c in [col_party, col_receipt, col_segment, col_cheque_transfer] if c in bb_df.columns]
        largest_receipts = bb_df.nlargest(20, col_receipt)[display_cols]
        st.dataframe(largest_receipts, hide_index=True)
        
        # Rule 4: Segment Dependency (>60%)
        if col_segment in bb_df.columns and total_receipt_amount > 0:
            st.markdown("##### Rule 4: Segment Dependency (>60%)")
            seg_pct = (bb_df.groupby(col_segment)[col_receipt].sum() / total_receipt_amount * 100).reset_index()
            seg_pct.rename(columns={col_receipt: 'Receipt Amount %'}, inplace=True)
            seg_dep = seg_pct[seg_pct['Receipt Amount %'] > 60].sort_values('Receipt Amount %', ascending=False)
            if not seg_dep.empty:
                st.dataframe(seg_dep, hide_index=True)
            else:
                st.success("No segment exceeds 60% dependency.")
                
        # Rule 6: CMS vs NON CMS Imbalance
        if col_cms in bb_df.columns and total_receipt_amount > 0:
            st.markdown("##### Rule 6: CMS vs NON CMS Imbalance")
            if (cms_amt / total_receipt_amount) > 0.8:
                st.warning(f"Heavy CMS Imbalance: CMS contributes {cms_amt/total_receipt_amount*100:.1f}%")
            elif (non_cms_amt / total_receipt_amount) > 0.8:
                st.warning(f"Heavy NON CMS Imbalance: NON CMS contributes {non_cms_amt/total_receipt_amount*100:.1f}%")
            else:
                st.success("CMS and NON CMS are reasonably balanced.")
                
        # Rule 8: Data Quality Checks
        st.markdown("##### Rule 8: Data Quality Checks")
        quality_issues = []
        if col_party in bb_df.columns:
            missing_party = bb_df[bb_df[col_party].isna() | (bb_df[col_party] == '')]
            if not missing_party.empty: quality_issues.append({"Issue": "Blank Party Name", "Count": len(missing_party)})
        if col_segment in bb_df.columns:
            missing_seg = bb_df[bb_df[col_segment].isna() | (bb_df[col_segment] == '')]
            if not missing_seg.empty: quality_issues.append({"Issue": "Blank Segment", "Count": len(missing_seg)})
        if col_account in bb_df.columns:
            missing_acc = bb_df[bb_df[col_account].isna() | (bb_df[col_account] == '')]
            if not missing_acc.empty: quality_issues.append({"Issue": "Blank Account Name", "Count": len(missing_acc)})
        if col_cheque_no in bb_df.columns:
            missing_chq = bb_df[(bb_df[col_cheque_transfer].astype(str).str.contains('cheque', case=False, na=False)) & (bb_df[col_cheque_no].isna() | (bb_df[col_cheque_no] == ''))]
            if not missing_chq.empty: quality_issues.append({"Issue": "Blank Cheque No (for Cheques)", "Count": len(missing_chq)})
            
        if quality_issues:
            st.dataframe(pd.DataFrame(quality_issues), hide_index=True)
        else:
            st.success("No major data quality issues found.")
