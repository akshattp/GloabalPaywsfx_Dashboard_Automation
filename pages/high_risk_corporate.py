import pandas as pd
import streamlit as st
import plotly.express as px

from utils import render_page_header, render_table_with_options, human_readable_amount


def render_high_risk_corporate_page(df: pd.DataFrame, risk_df: pd.DataFrame, risk_flags: list[str]):
    render_page_header('HIGH RISK CORPORATE', 'Automate corporate risk categorization and identify high-risk exposure using the Party Master.', df=df, download_key='download_hrc')

    # ========================================================================
    # 2. PARTY MASTER FILE UPLOAD & ENRICHMENT
    # ========================================================================
    st.markdown('### Party Master Integration')
    col_pm, _ = st.columns([1, 1])
    with col_pm:
        pm_file = st.file_uploader("Upload Party Master New report.csv", type=['csv'], key='pm_uploader')

    if not pm_file:
        st.info("Please upload the **Party Master New report.csv** file to enrich corporate risk categories.")
        return

    try:
        pm_df = pd.read_csv(pm_file)
    except Exception as e:
        st.error(f"Error reading Party Master file: {e}")
        return

    if 'CUSTOMERCODE' not in pm_df.columns or 'RISKCATEGORY' not in pm_df.columns:
        st.error("Uploaded file must contain 'CUSTOMERCODE' and 'RISKCATEGORY' columns.")
        return

    if 'Party Code' not in df.columns:
        st.error("Raw transaction dataset must contain a 'Party Code' column to perform the match.")
        return

    # Prepare Mapping Dictionary
    pm_mapping = pm_df[['CUSTOMERCODE', 'RISKCATEGORY']].copy()
    pm_mapping['CUSTOMERCODE'] = pm_mapping['CUSTOMERCODE'].astype(str).str.strip().str.upper()
    pm_mapping = pm_mapping.drop_duplicates(subset=['CUSTOMERCODE'])

    # Prepare Base Transaction Data
    work_df = df.copy()
    work_df['Corporate_Code'] = work_df['Party Code'].astype(str).str.strip().str.upper()
    work_df['Corporate_Code'] = work_df['Corporate_Code'].replace(['NAN', 'NONE', 'NULL', ''], 'UNKNOWN_CODE')

    # Merge (VLOOKUP Style)
    enriched_df = pd.merge(work_df, pm_mapping, left_on='Corporate_Code', right_on='CUSTOMERCODE', how='left')

    def clean_risk_category(val):
        if pd.isna(val) or str(val).strip() == '':
            return 'Unknown Risk'
        val_str = str(val).strip().upper()
        if 'HIGH' in val_str: return 'High Risk'
        if 'MEDIUM' in val_str: return 'Medium Risk'
        if 'LOW' in val_str: return 'Low Risk'
        return 'Unknown Risk'

    enriched_df['Risk Classification'] = enriched_df['RISKCATEGORY'].apply(clean_risk_category)

    # ========================================================================
    # 3. BASE DATA SETUP
    # ========================================================================
    view_df = enriched_df

    # ========================================================================
    # 4. KPI REQUIREMENTS
    # ========================================================================
    base_total_corps = view_df['Corporate_Code'].nunique()

    hr_df = view_df[view_df['Risk Classification'] == 'High Risk']
    h_cnt = hr_df['Corporate_Code'].nunique()
    h_amt = hr_df['Net Amt'].sum(min_count=1) if 'Net Amt' in hr_df.columns else 0
    h_pct = (h_cnt / base_total_corps * 100) if base_total_corps > 0 else 0

    st.markdown('---')
    st.markdown('### Corporate Risk Overview')

    st.markdown("""
    <style>
    .hrc-kpi-card {
        background-color: #ffffff;
        border: 1px solid #e5e5e5;
        border-radius: 12px;
        padding: 20px;
        position: relative;
        height: 100%;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.04);
        margin-bottom: 16px;
    }
    .hrc-kpi-badge {
        position: absolute;
        top: 16px;
        right: 16px;
        background-color: #f8fafc;
        color: #0f172a;
        font-size: 12px;
        font-weight: 700;
        padding: 4px 8px;
        border-radius: 6px;
        border: 1px solid #e2e8f0;
    }
    .hrc-kpi-title {
        font-size: 13px;
        font-weight: 600;
        color: #64748b;
        margin-bottom: 8px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .hrc-kpi-value {
        font-size: 28px;
        font-weight: 700;
        color: #0f172a;
        margin-bottom: 4px;
        line-height: 1.2;
    }
    .hrc-kpi-entity {
        font-size: 16px;
        font-weight: 700;
        color: #0f172a;
        margin-bottom: 12px;
        line-height: 1.3;
        word-break: break-word;
    }
    .hrc-kpi-stat {
        font-size: 14px;
        color: #475569;
        margin-bottom: 4px;
        display: flex;
        align-items: center;
    }
    .hrc-kpi-stat strong {
        font-weight: 600;
        color: #0f172a;
        margin-right: 6px;
    }
    </style>
    """, unsafe_allow_html=True)

    def _gen_basic_card(title, value1, value2=None):
        val2_html = f'<div class="hrc-kpi-stat" style="margin-top: 8px;">{value2}</div>' if value2 else ''
        return f'''<div class="hrc-kpi-card">
<div class="hrc-kpi-title">{title}</div>
<div class="hrc-kpi-value">{value1}</div>
{val2_html}
</div>'''

    def _gen_intel_card(title, entity, count, exposure, pct):
        badge = f'<div class="hrc-kpi-badge">{pct:.1f}%</div>' if pct else ''
        return f'''<div class="hrc-kpi-card">
{badge}
<div class="hrc-kpi-title">{title}</div>
<div class="hrc-kpi-entity">{entity}</div>
<div class="hrc-kpi-stat"><strong>Count:</strong> {count:,}</div>
<div class="hrc-kpi-stat"><strong>Net Amount:</strong> {human_readable_amount(exposure)}</div>
</div>'''

    kpi_r1 = st.columns(3)
    with kpi_r1[0]: st.markdown(_gen_basic_card("Total Corporates Analyzed", f"{base_total_corps:,}"), unsafe_allow_html=True)
    with kpi_r1[1]: st.markdown(_gen_basic_card("High Risk", f"{h_cnt:,}", f"Contribution: {h_pct:.1f}%"), unsafe_allow_html=True)
    with kpi_r1[2]: st.markdown(_gen_basic_card("High Risk Amount", human_readable_amount(h_amt)), unsafe_allow_html=True)

    def get_top_risk_entity(col):
        if col not in hr_df.columns or hr_df.empty:
            return 'N/A', 0, 0, 0
        agg = hr_df.groupby(col).agg(Count=('Net Amt', 'size'), Exp=('Net Amt', 'sum')).reset_index()
        if agg.empty:
            return 'N/A', 0, 0, 0
        agg = agg.sort_values('Exp', ascending=False)
        top = agg.iloc[0]
        pct = (top['Exp'] / h_amt * 100) if h_amt > 0 else 0
        return top[col], top['Count'], top['Exp'], pct

    corp_n, corp_c, corp_e, corp_p = get_top_risk_entity('Corporate_Code')
    prod_n, prod_c, prod_e, prod_p = get_top_risk_entity('Product')
    seg_n, seg_c, seg_e, seg_p = get_top_risk_entity('Segments')
    br_n, br_c, br_e, br_p = get_top_risk_entity('Branch Name')

    kpi_r2 = st.columns(4)
    with kpi_r2[0]: st.markdown(_gen_intel_card("Highest Risk Corporate", corp_n, corp_c, corp_e, corp_p), unsafe_allow_html=True)
    with kpi_r2[1]: st.markdown(_gen_intel_card("Highest Risk Product", prod_n, prod_c, prod_e, prod_p), unsafe_allow_html=True)
    with kpi_r2[2]: st.markdown(_gen_intel_card("Highest Risk Segment", seg_n, seg_c, seg_e, seg_p), unsafe_allow_html=True)
    with kpi_r2[3]: st.markdown(_gen_intel_card("Highest Risk Branch", br_n, br_c, br_e, br_p), unsafe_allow_html=True)

    # ========================================================================
    # 5. CHART METRIC CONTROLS
    # ========================================================================
    st.markdown('---')
    col_empty, col_metric = st.columns([3, 1])
    
    with col_metric:
        chart_metric = st.radio(
            "Chart Metric:",
            ["Count", "Net Amount"],
            horizontal=True,
            label_visibility='collapsed',
            key='hrc_metric_toggle'
        )

    # Dynamic variables based on toggle
    target_y = 'Net_Amt' if chart_metric == 'Net Amount' else 'Transaction_Count'
    y_label = 'Net Amount' if chart_metric == 'Net Amount' else 'Count of Transactions'

    st.markdown('---')

    if view_df.empty:
        st.warning("No records match the current Risk Category selection.")
        return

    # ========================================================================
    # 5. ADDITIONAL ANALYTICS & CHARTS
    # ========================================================================
    def agg_data(df_in, group_cols):
        return df_in.groupby(group_cols).agg(
            Transaction_Count=('Net Amt', 'size'),
            Net_Amt=('Net Amt', 'sum')
        ).reset_index()

    ch_c1, ch_c2 = st.columns(2)

    with ch_c1:
        st.markdown("#### 1. Risk Category Distribution")
        dist_data = agg_data(view_df, 'Risk Classification')
        fig_dist = px.bar(
            dist_data, x='Risk Classification', y=target_y,
            title="Risk Category Overview",
            text=target_y, labels={target_y: y_label},
            hover_data={'Net_Amt': ':,.2f', 'Transaction_Count': True}
        )
        fig_dist.update_traces(textposition='outside')
        st.plotly_chart(fig_dist, use_container_width=True)

    with ch_c2:
        st.markdown("#### 2. Corporate Concentration (Top 15)")
        corp_data = agg_data(view_df, 'Corporate_Code').sort_values(target_y, ascending=False).head(15)
        fig_corp = px.bar(
            corp_data, x='Corporate_Code', y=target_y,
            title="Top Corporates by Target Metric",
            text=target_y, labels={target_y: y_label, 'Corporate_Code': 'Corporate Code'},
            hover_data={'Net_Amt': ':,.2f', 'Transaction_Count': True}
        )
        fig_corp.update_traces(textposition='outside')
        st.plotly_chart(fig_corp, use_container_width=True)

    ch_c3, ch_c4 = st.columns(2)

    with ch_c3:
        st.markdown("#### 3. Branch-wise Risk Exposure")
        if 'Branch Name' in view_df.columns:
            branch_data = agg_data(view_df, ['Branch Name', 'Risk Classification']).sort_values(target_y, ascending=False)
            fig_branch = px.bar(
                branch_data.head(30), x='Branch Name', y=target_y, color='Risk Classification',
                title="Branch Exposure Profile",
                labels={target_y: y_label},
                hover_data={'Net_Amt': ':,.2f', 'Transaction_Count': True}
            )
            st.plotly_chart(fig_branch, use_container_width=True)

    with ch_c4:
        st.markdown("#### 4. Visiting Country-wise Risk Exposure")
        if 'Visiting Country' in view_df.columns:
            country_data = agg_data(view_df, ['Visiting Country', 'Risk Classification']).sort_values(target_y, ascending=False)
            fig_country = px.bar(
                country_data.head(30), x='Visiting Country', y=target_y, color='Risk Classification',
                title="Country Exposure Profile",
                labels={target_y: y_label},
                hover_data={'Net_Amt': ':,.2f', 'Transaction_Count': True}
            )
            st.plotly_chart(fig_country, use_container_width=True)

    ch_c5, ch_c6 = st.columns(2)

    with ch_c5:
        st.markdown("#### 5. Product-wise Risk Exposure")
        if 'Product' in view_df.columns:
            product_data = agg_data(view_df, ['Product', 'Risk Classification']).sort_values(target_y, ascending=False)
            fig_product = px.bar(
                product_data.head(30), x='Product', y=target_y, color='Risk Classification',
                title="Product Exposure Profile",
                labels={target_y: y_label},
                hover_data={'Net_Amt': ':,.2f', 'Transaction_Count': True}
            )
            st.plotly_chart(fig_product, use_container_width=True)
            
            st.markdown("#### Product Breakdown")
            prod_table_data = view_df.groupby('Product').agg(
                Count=('Net Amt', 'size'),
                Net_Amount=('Net Amt', 'sum')
            ).reset_index()
            
            total_count = prod_table_data['Count'].sum()
            total_amt = prod_table_data['Net_Amount'].sum()
            
            prod_table_data['Count %'] = (prod_table_data['Count'] / total_count * 100) if total_count > 0 else 0
            prod_table_data['Net Amount %'] = (prod_table_data['Net_Amount'] / total_amt * 100) if total_amt > 0 else 0
            
            prod_table_data = prod_table_data.sort_values('Net_Amount', ascending=False)
            
            total_row = pd.DataFrame({
                'Product': ['**TOTAL**'],
                'Count': [total_count],
                'Count %': [100.0],
                'Net_Amount': [total_amt],
                'Net Amount %': [100.0]
            })
            
            display_prod_table = pd.concat([prod_table_data, total_row], ignore_index=True)
            display_prod_table.rename(columns={'Net_Amount': 'Net Amount'}, inplace=True)
            
            def highlight_total_row(row):
                if row['Product'] == '**TOTAL**':
                    return ['background-color: #f8fafc; font-weight: bold; border-top: 2px solid #e2e8f0;'] * len(row)
                return [''] * len(row)
                
            st.dataframe(
                display_prod_table.style.apply(highlight_total_row, axis=1).format({
                    'Count': '{:,.0f}',
                    'Count %': '{:.2f}%',
                    'Net Amount': '${:,.0f}',
                    'Net Amount %': '{:.2f}%'
                }),
                use_container_width=True, hide_index=True
            )

    with ch_c6:
        st.markdown("#### 6. Daily / Weekly Risk Trend")
        if 'Date' in view_df.columns:
            trend_agg = st.radio("Trend Aggregation:", ["DAILY", "WEEKLY"], horizontal=True, label_visibility='collapsed', key='hrc_trend_agg')

            if trend_agg == "DAILY":
                trend_data = view_df.groupby([view_df['Date'].dt.date, 'Risk Classification']).agg(Transaction_Count=('Net Amt', 'size'), Net_Amt=('Net Amt', 'sum')).reset_index()
                trend_data.rename(columns={'Date': 'Time'}, inplace=True)
            else:
                trend_data = view_df.groupby([pd.Grouper(key='Date', freq='W-MON'), 'Risk Classification']).agg(Transaction_Count=('Net Amt', 'size'), Net_Amt=('Net Amt', 'sum')).reset_index()
                trend_data['Date'] = trend_data['Date'].dt.date
                trend_data.rename(columns={'Date': 'Time'}, inplace=True)

            fig_trend = px.line(trend_data, x='Time', y=target_y, color='Risk Classification', title=f"Risk Trend ({trend_agg})", markers=True, labels={target_y: y_label}, hover_data={'Net_Amt': ':,.2f', 'Transaction_Count': True})
            st.plotly_chart(fig_trend, use_container_width=True)

    # ========================================================================
    # 6. TABLE REQUIREMENTS
    # ========================================================================
    st.markdown('---')
    st.markdown('### Related Transaction Records')

    display_df = view_df.drop(columns=['Corporate_Code', 'CUSTOMERCODE', 'RISKCATEGORY'], errors='ignore')
    
    render_table_with_options(display_df, key_prefix='hrc_transactions')