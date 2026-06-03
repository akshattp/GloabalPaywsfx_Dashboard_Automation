import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from charts import plot_bar, plot_donut, plot_trend
from utils import human_readable_amount, render_page_header, render_download_button, render_kpi_grid, render_table_with_options


def _build_observation(filtered_df: pd.DataFrame):
    total = len(filtered_df)
    if total == 0:
        return 'No tour operator transactions found for the current selection.'
    top_branch = filtered_df.groupby('Branch Name')['Net Amt'].sum(min_count=1).idxmax() if 'Branch Name' in filtered_df.columns else None
    top_corporate = filtered_df.groupby('Corporate')['Net Amt'].sum(min_count=1).idxmax() if 'Corporate' in filtered_df.columns else None
    percentage = filtered_df['Net Amt'].sum(min_count=1) / filtered_df['Net Amt'].sum(min_count=1) * 100 if filtered_df['Net Amt'].sum(min_count=1) else 0
    return (
        f"Tour operator transactions account for {percentage:.1f}% of filtered volume. "
        f"Top branch: {top_branch or 'N/A'}. Top corporate exposure: {top_corporate or 'N/A'}."
    )


def plot_purpose_split(filtered_df: pd.DataFrame):
    """Stacked bar chart showing MICE vs Remittance split by Purpose."""
    if filtered_df.empty or 'Purpose' not in filtered_df.columns:
        return None
    
    # Create purpose summary with split
    purpose_data = filtered_df.groupby('Purpose').agg(
        Total_Amount=('Net Amt', 'sum'),
        Count=('Net Amt', 'size')
    ).reset_index().sort_values('Total_Amount', ascending=False).head(10)

    fig = px.pie(
        purpose_data,
        names='Purpose',
        values='Total_Amount',
        title='Tour Operator Purpose Mix',
        color='Purpose',
        color_discrete_map={
            'REMITTANCE BY TOUR OPERATORS': '#111111',
            'MICE - REMITTANCE BY TOUR OPERATORS': '#888888'
        }
    )
    fig.update_traces(textinfo='percent+label', pull=[0.05]*len(purpose_data))
    fig.update_layout(margin={'l': 15, 'r': 15, 't': 45, 'b': 80})
    return fig


def plot_branch_count(filtered_df: pd.DataFrame):
    """Branch chart: stacked bar chart segmented by MICE vs Remittance."""
    if filtered_df.empty or 'Branch Name' not in filtered_df.columns:
        return None, None
    
    df_chart = filtered_df.copy()
    df_chart['Purpose Type'] = df_chart['Purpose'].apply(
        lambda p: 'MICE - REMITTANCE BY TOUR OPERATORS' if 'MICE' in str(p).upper() else 'REMITTANCE BY TOUR OPERATORS'
    )
    
    # Filter to Top 15 Branches by total count
    branch_totals = df_chart.groupby('Branch Name')['Net Amt'].size().nlargest(15).index
    chart_data = df_chart[df_chart['Branch Name'].isin(branch_totals)]
    
    branch_data = chart_data.groupby(['Branch Name', 'Purpose Type']).agg(
        Count=('Net Amt', 'size'),
        Net_Amt=('Net Amt', 'sum')
    ).reset_index()
    
    total_for_pct = branch_data.groupby('Branch Name')['Count'].transform('sum')
    branch_data['% Contribution'] = (branch_data['Count'] / total_for_pct * 100).fillna(0)
    
    branch_data['Total_Branch_Count'] = branch_data.groupby('Branch Name')['Count'].transform('sum')
    branch_data = branch_data.sort_values(['Total_Branch_Count', 'Branch Name', 'Purpose Type'], ascending=[True, True, True])
    branch_data['Formatted_Amt'] = branch_data['Net_Amt'].apply(human_readable_amount)

    fig = px.bar(
        branch_data,
        x='Count',
        y='Branch Name',
        color='Purpose Type',
        orientation='h',
        title='Top Tour Operator Branches (by Occurrence)',
        labels={'Count': 'Transaction Count', 'Branch Name': 'Branch', 'Purpose Type': 'Purpose'},
        text='Count',
        barmode='stack',
        color_discrete_map={
            'REMITTANCE BY TOUR OPERATORS': '#111111',
            'MICE - REMITTANCE BY TOUR OPERATORS': '#888888'
        },
        custom_data=['Purpose Type', 'Formatted_Amt', '% Contribution']
    )
    
    fig.update_traces(
        textposition='inside',
        hovertemplate='<b>%{y}</b><br>Purpose: %{customdata[0]}<br>Count: %{x}<br>Net Amount: %{customdata[1]}<br>Contribution: %{customdata[2]:.1f}%<extra></extra>'
    )
    
    fig.update_layout(
        margin={'l': 150, 'r': 15, 't': 60, 'b': 15},
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            title=None
        )
    )
    
    # Breakdown Table for the Top Branches
    table_data = chart_data.groupby('Branch Name').agg(
        Count=('Net Amt', 'size'),
        Net_Amt=('Net Amt', 'sum')
    ).reset_index()

    table_data.rename(
        columns={'Net_Amt': 'Net Amt'},
        inplace=True
    )
    
    total_count = table_data['Count'].sum()
    total_amt = table_data['Net Amt'].sum()
    
    table_data['Count %'] = (table_data['Count'] / total_count * 100).fillna(0)
    table_data['Net Amt %'] = (table_data['Net Amt'] / total_amt * 100).fillna(0)
    
    total_row = pd.DataFrame({
        'Branch Name': ['**TOTAL**'],
        'Count': [total_count],
        'Count %': [100.0],
        'Net Amt': [total_amt],
        'Net Amt %': [100.0]
    })
    display_table = pd.concat([table_data, total_row], ignore_index=True)
    
    return fig, display_table


def plot_corporate_count(filtered_df: pd.DataFrame):
    """Corporate chart: stacked bar chart segmented by MICE vs Remittance."""
    if filtered_df.empty or 'Corporate' not in filtered_df.columns:
        return None, None
    
    df_chart = filtered_df.copy()
    df_chart['Purpose Type'] = df_chart['Purpose'].apply(
        lambda p: 'MICE - REMITTANCE BY TOUR OPERATORS' if 'MICE' in str(p).upper() else 'REMITTANCE BY TOUR OPERATORS'
    )
    
    # Filter to Top 15 Corporates by total count
    corp_totals = df_chart.groupby('Corporate')['Net Amt'].size().nlargest(15).index
    chart_data = df_chart[df_chart['Corporate'].isin(corp_totals)]
    
    corp_data = chart_data.groupby(['Corporate', 'Purpose Type']).agg(
        Count=('Net Amt', 'size'),
        Net_Amt=('Net Amt', 'sum')
    ).reset_index()
    
    total_for_pct = corp_data.groupby('Corporate')['Count'].transform('sum')
    corp_data['% Contribution'] = (corp_data['Count'] / total_for_pct * 100).fillna(0)
    
    corp_data['Total_Corp_Count'] = corp_data.groupby('Corporate')['Count'].transform('sum')
    corp_data = corp_data.sort_values(['Total_Corp_Count', 'Corporate', 'Purpose Type'], ascending=[True, True, True])
    corp_data['Formatted_Amt'] = corp_data['Net_Amt'].apply(human_readable_amount)

    fig = px.bar(
        corp_data,
        x='Count',
        y='Corporate',
        color='Purpose Type',
        orientation='h',
        title='Top Tour Operator',
        labels={'Count': 'Transaction Count', 'Corporate': 'Operator', 'Purpose Type': 'Purpose'},
        text='Count',
        barmode='stack',
        color_discrete_map={
            'REMITTANCE BY TOUR OPERATORS': '#111111',
            'MICE - REMITTANCE BY TOUR OPERATORS': '#888888'
        },
        custom_data=['Purpose Type', 'Formatted_Amt', '% Contribution']
    )
    
    fig.update_traces(
        textposition='inside',
        hovertemplate='<b>%{y}</b><br>Purpose: %{customdata[0]}<br>Count: %{x}<br>Net Amount: %{customdata[1]}<br>Contribution: %{customdata[2]:.1f}%<extra></extra>'
    )
    
    fig.update_layout(
        margin={'l': 150, 'r': 15, 't': 60, 'b': 15},
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            title=None
        )
    )
    
    # Breakdown Table for the Top Corporates
    table_data = chart_data.groupby('Corporate').agg(
        Count=('Net Amt', 'size'),
        Net_Amount=('Net Amt', 'sum')
    ).reset_index()
    
    total_count = table_data['Count'].sum()
    total_amt = table_data['Net_Amount'].sum()
    
    table_data['Count %'] = (table_data['Count'] / total_count * 100).fillna(0)
    table_data['Net Amount %'] = (table_data['Net_Amount'] / total_amt * 100).fillna(0)
    
    table_data = table_data.sort_values('Count', ascending=False)
    display_table = table_data.rename(columns={'Net_Amount': 'Net Amount', 'Corporate': 'Operator'})
    
    return fig, display_table


def plot_country_combo(filtered_df: pd.DataFrame):
    """Combo chart: line chart for MICE vs Remittance count, bar chart for amount."""
    if filtered_df.empty or 'Visiting Country' not in filtered_df.columns or 'Purpose' not in filtered_df.columns:
        return None
    
    # Separate MICE and Remittance transactions
    mice_df = filtered_df[filtered_df['Purpose'].str.contains('MICE', case=False, na=False)].copy()
    remit_df = filtered_df[filtered_df['Purpose'].str.contains('REMITTANCE', case=False, na=False) & ~filtered_df['Purpose'].str.contains('MICE', case=False, na=False)].copy()
    
    # Aggregate by country for lines (count) and bars (amount)
    mice_country = mice_df.groupby('Visiting Country').agg(
        MICE_Count=('Net Amt', 'size'),
        MICE_Amount=('Net Amt', 'sum')
    ).reset_index()
    
    remit_country = remit_df.groupby('Visiting Country').agg(
        Remit_Count=('Net Amt', 'size'),
        Remit_Amount=('Net Amt', 'sum')
    ).reset_index()
    
    # Merge and fill missing values
    country_data = mice_country.merge(remit_country, on='Visiting Country', how='outer').fillna(0)
    country_data['Total_Amount'] = country_data['MICE_Amount'] + country_data['Remit_Amount']
    country_data = country_data.sort_values('Total_Amount', ascending=False).head(15)
    
    # Create combo figure
    fig = go.Figure()
    
    # Add MICE line
    fig.add_trace(go.Scatter(
        x=country_data['Visiting Country'],
        y=country_data['MICE_Count'],
        name='MICE Remittance (Count)',
        mode='lines+markers',
        yaxis='y',
        line=dict(color='#636EFA', width=3)
    ))
    
    # Add Remittance line
    fig.add_trace(go.Scatter(
        x=country_data['Visiting Country'],
        y=country_data['Remit_Count'],
        name='Remittance (Count)',
        mode='lines+markers',
        yaxis='y',
        line=dict(color='#EF553B', width=3)
    ))
    
    # Add amount bars (secondary y-axis)
    fig.add_trace(go.Bar(
        x=country_data['Visiting Country'],
        y=country_data['Total_Amount'],
        name='Total Amount (USD)',
        yaxis='y2',
        marker=dict(color='#00CC96', opacity=0.6),
        text=['$' + f"{amt:,.0f}" for amt in country_data['Total_Amount']],
        textposition='outside'
    ))
    
    fig.update_layout(
        title='Country Operator: Remittance Count (Lines) & Amount (Bars)',
        xaxis=dict(title='Visiting Country'),
        yaxis=dict(title=dict(text='Transaction Count', font=dict(color='#636EFA'))),
        yaxis2=dict(title=dict(text='Amount (USD)', font=dict(color='#00CC96')), overlaying='y', side='right'),
        hovermode='x unified',
        xaxis_tickangle=-45,
        margin={'l': 15, 'r': 60, 't': 60, 'b': 80},
        legend=dict(x=0.01, y=0.99)
    )
    
    return fig


def render_tour_operator_page(filtered_df: pd.DataFrame, risk_df=None, risk_flags=None):
    render_page_header('Tour Operator', 'Tour operator remittance review with branch, corporate and country concentration analysis.', df=filtered_df, download_key='download_button_tour_operator')

    # Calculate KPIs
    total_txn = len(filtered_df)
    total_amount = filtered_df['Net Amt'].sum(min_count=1)

    # Compute PS Amount for the current filter context
    if risk_df is not None and 'Txn Type' in risk_df.columns:
        ps_total = risk_df.loc[risk_df['Txn Type'] == 'PS', 'Net Amt'].sum(min_count=1)
    elif 'Txn Type' in filtered_df.columns:
        ps_total = filtered_df.loc[filtered_df['Txn Type'] == 'PS', 'Net Amt'].sum(min_count=1)
    else:
        ps_total = 0

    # Contribution to PS %: (Tour Operator amount for selected purposes / Total PS amount) * 100
    contribution_to_ps = (total_amount / ps_total * 100) if ps_total > 0 else 0

    render_kpi_grid([
        ('Tour Operator Txn Count', total_txn),
        ('Tour Operator Amount', human_readable_amount(total_amount)),
        ('Contribution to PS %', f'{contribution_to_ps:.1f}%', 'Tour Operator amount / Total PS amount * 100'),
    ])

    st.markdown("""
    <style>
    .to-kpi-card {
        background-color: #ffffff;
        border: 1px solid #e5e5e5;
        border-radius: 12px;
        padding: 20px;
        position: relative;
        height: 100%;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.04);
        margin-bottom: 16px;
    }
    .to-kpi-title {
        font-size: 14px;
        font-weight: 600;
        color: #64748b;
        margin-bottom: 8px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .to-kpi-entity {
        font-size: 18px;
        font-weight: 700;
        color: #0f172a;
        margin-bottom: 12px;
        line-height: 1.3;
        word-break: break-word;
    }
    .to-kpi-stat {
        font-size: 16px;
        color: #475569;
        margin-bottom: 4px;
        display: flex;
        align-items: center;
    }
    .to-kpi-stat strong {
        font-weight: 600;
        color: #0f172a;
        margin-right: 6px;
    }
    </style>
    """, unsafe_allow_html=True)

    def _generate_intelligence_card(title, entity_name, count, count_pct, amount, amount_pct):
        return f"""<div class="to-kpi-card">
<div class="to-kpi-title">{title}</div>
<div class="to-kpi-entity">{entity_name}</div>
<div class="to-kpi-stat"><strong>Count:</strong> {count:,}</div>
<div class="to-kpi-stat"><strong>Count %:</strong> {count_pct:.2f}%</div>
<div class="to-kpi-stat" style="margin-top: 12px;"><strong>Amount:</strong> {human_readable_amount(amount)}</div>
<div class="to-kpi-stat"><strong>Amount %:</strong> {amount_pct:.2f}%</div>
</div>"""

    op_name, op_count, op_count_pct, op_amt, op_amt_pct = 'N/A', 0, 0, 0, 0
    if 'Corporate' in filtered_df.columns and not filtered_df.empty:
        op_agg = filtered_df.groupby('Corporate').agg(Count=('Net Amt', 'size'), Amount=('Net Amt', 'sum')).reset_index().sort_values('Count', ascending=False)
        if not op_agg.empty:
            op_name = op_agg.iloc[0]['Corporate']
            op_count = op_agg.iloc[0]['Count']
            op_amt = op_agg.iloc[0]['Amount']
            op_count_pct = (op_count / total_txn * 100) if total_txn > 0 else 0
            op_amt_pct = (op_amt / total_amount * 100) if total_amount > 0 else 0

    benef_name, benef_count, benef_count_pct, benef_amt, benef_amt_pct = 'N/A', 0, 0, 0, 0
    b_col = 'Beneficiary Type Load or Reload'
    if b_col and not filtered_df.empty:
        b_agg = filtered_df.groupby(b_col).agg(Count=('Net Amt', 'size'), Amount=('Net Amt', 'sum')).reset_index().sort_values('Count', ascending=False)
        if not b_agg.empty:
            benef_name = b_agg.iloc[0][b_col]
            benef_count = b_agg.iloc[0]['Count']
            benef_amt = b_agg.iloc[0]['Amount']
            benef_count_pct = (benef_count / total_txn * 100) if total_txn > 0 else 0
            benef_amt_pct = (benef_amt / total_amount * 100) if total_amount > 0 else 0

    branch_name, branch_count, branch_count_pct, branch_amt, branch_amt_pct = 'N/A', 0, 0, 0, 0
    if 'Branch Name' in filtered_df.columns and not filtered_df.empty and total_txn > 0:
        br_agg = filtered_df.groupby('Branch Name').agg(Count=('Net Amt', 'size'), Amount=('Net Amt', 'sum')).reset_index().sort_values('Count', ascending=False)
        if not br_agg.empty:
            branch_name = br_agg.iloc[0]['Branch Name']
            branch_count = br_agg.iloc[0]['Count']
            branch_amt = br_agg.iloc[0]['Amount']
            branch_count_pct = (branch_count / total_txn * 100) if total_txn > 0 else 0
            branch_amt_pct = (branch_amt / total_amount * 100) if total_amount > 0 else 0

    country_name, country_count, country_count_pct, country_amt, country_amt_pct = 'N/A', 0, 0, 0, 0
    if 'Visiting Country' in filtered_df.columns and not filtered_df.empty and total_txn > 0:
        vc_agg = filtered_df.groupby('Visiting Country').agg(Count=('Net Amt', 'size'), Amount=('Net Amt', 'sum')).reset_index().sort_values('Count', ascending=False)
        if not vc_agg.empty:
            country_name = vc_agg.iloc[0]['Visiting Country']
            country_count = vc_agg.iloc[0]['Count']
            country_amt = vc_agg.iloc[0]['Amount']
            country_count_pct = (country_count / total_txn * 100) if total_txn > 0 else 0
            country_amt_pct = (country_amt / total_amount * 100) if total_amount > 0 else 0

    st.markdown('### Operator Intelligence')
    int_cols = st.columns(4)
    with int_cols[0]:
        st.markdown(_generate_intelligence_card('Best Tour Operator', op_name, op_count, op_count_pct, op_amt, op_amt_pct), unsafe_allow_html=True)
    with int_cols[1]:
        st.markdown(_generate_intelligence_card('Best Beneficiary', benef_name, benef_count, benef_count_pct, benef_amt, benef_amt_pct), unsafe_allow_html=True)
    with int_cols[2]:
        st.markdown(_generate_intelligence_card('Best Branch by Occurrence', branch_name, branch_count, branch_count_pct, branch_amt, branch_amt_pct), unsafe_allow_html=True)
    with int_cols[3]:
        st.markdown(_generate_intelligence_card('Best Visiting Country', country_name, country_count, country_count_pct, country_amt, country_amt_pct), unsafe_allow_html=True)

    st.markdown('---')

    # Charts
    purpose_fig = plot_purpose_split(filtered_df)
    if purpose_fig:
        st.plotly_chart(purpose_fig, use_container_width=True)

    branch_col, corp_col = st.columns(2)
    
    with branch_col:
        branch_res = plot_branch_count(filtered_df)
        if isinstance(branch_res, tuple) and branch_res[0] is not None:
            branch_fig, branch_table = branch_res
            st.plotly_chart(branch_fig, use_container_width=True)
            st.markdown("**Branch Segment Breakdown**")
            st.dataframe(
                branch_table.style.format({
                    'Count': '{:,.0f}', 'Count %': '{:.2f}%',
                    'Net Amt': lambda x: human_readable_amount(x) if isinstance(x, (int, float)) else x,
                    'Net Amt %': '{:.2f}%'
                }),
                use_container_width=True, hide_index=True
            )
        elif branch_res is not None and not isinstance(branch_res, tuple):
            st.plotly_chart(branch_res, use_container_width=True)
    
    with corp_col:
        corp_res = plot_corporate_count(filtered_df)
        if isinstance(corp_res, tuple) and corp_res[0] is not None:
            corp_fig, corp_table = corp_res
            st.plotly_chart(corp_fig, use_container_width=True)
            st.markdown("**Operator Breakdown**")
            st.dataframe(
                corp_table.style.format({
                    'Count': '{:,.0f}', 'Count %': '{:.2f}%',
                    'Net Amt': lambda x: human_readable_amount(x) if isinstance(x, (int, float)) else x,
                    'Net Amt %': '{:.2f}%'
                }),
                use_container_width=True, hide_index=True
            )
            
            total_count = corp_table['Count'].sum()
            total_amt = corp_table['Net Amount'].sum()
            
            st.markdown(f"""
            <div style="background-color: #f8fafc; padding: 12px 16px; border: 1px solid #e5e5e5; border-radius: 8px; font-weight: 700; color: #111111; display: flex; justify-content: space-between; font-size: 13px; margin-top: -12px; margin-bottom: 16px;">
                <div>TOTAL RECORDS: {int(total_count):,}</div>
                <div>TOTAL COUNT: {int(total_count):,}</div>
                <div>TOTAL NET AMOUNT: {human_readable_amount(total_amt)}</div>
            </div>
            """, unsafe_allow_html=True)
        elif corp_res is not None and not isinstance(corp_res, tuple):
            st.plotly_chart(corp_res, use_container_width=True)

    # Country combo chart
    country_fig = plot_country_combo(filtered_df)
    if country_fig:
        st.plotly_chart(country_fig, use_container_width=True)

    # Trend
    if 'Date' in filtered_df.columns:
        trend_df = filtered_df.groupby('Date').agg(Total_Amount=('Net Amt', 'sum')).reset_index()
        st.plotly_chart(plot_trend(trend_df, 'Date', 'Total_Amount', 'Tour Operator Amount Trend'), use_container_width=True)

    st.markdown('### Drilldown Table')
    render_table_with_options(filtered_df.sort_values('Net Amt', ascending=False), key_prefix='tourop_drilldown')
    st.markdown('### Automated Observation')
    st.info(_build_observation(filtered_df))
