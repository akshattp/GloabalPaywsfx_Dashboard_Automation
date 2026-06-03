import streamlit as st
import pandas as pd
import plotly.express as px

from charts import plot_bar, plot_donut, plot_trend, plot_branch_comparison
from charts.theme import apply_enterprise_chart_style
from utils import human_readable_amount, render_table_with_options


def build_download_button(df: pd.DataFrame):
    csv = df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label='Download filtered transactions',
        data=csv,
        file_name='filtered_transactions.csv',
        mime='text/csv',
    )


def render_kpi_cards(df: pd.DataFrame):
    total_transactions = len(df)
    total_net_amt = df['Net Amt'].sum() if 'Net Amt' in df.columns and not df.empty else 0
    
    ps_amount = df.loc[df['Txn Type'] == 'PS', 'Net Amt'].sum() if 'Txn Type' in df.columns else 0
    pb_amount = df.loc[df['Txn Type'] == 'PB', 'Net Amt'].sum() if 'Txn Type' in df.columns else 0
    ps_count = len(df.loc[df['Txn Type'] == 'PS']) if 'Txn Type' in df.columns else 0
    pb_count = len(df.loc[df['Txn Type'] == 'PB']) if 'Txn Type' in df.columns else 0

    ps_count_pct = (ps_count / total_transactions * 100) if total_transactions > 0 else 0
    ps_amt_pct = (ps_amount / total_net_amt * 100) if total_net_amt > 0 else 0
    pb_count_pct = (pb_count / total_transactions * 100) if total_transactions > 0 else 0
    pb_amt_pct = (pb_amount / total_net_amt * 100) if total_net_amt > 0 else 0

    average_transaction = df['Net Amt'].mean() if 'Net Amt' in df.columns and not df.empty else 0
    highest_transaction = df['Net Amt'].max() if 'Net Amt' in df.columns and not df.empty else 0
    lowest_transaction = df['Net Amt'].min() if 'Net Amt' in df.columns and not df.empty else 0
    
    highest_pct = (highest_transaction / total_net_amt * 100) if total_net_amt > 0 else 0
    lowest_pct = (lowest_transaction / total_net_amt * 100) if total_net_amt > 0 else 0

    date_range = f"{df['Date'].min().date()} → {df['Date'].max().date()}" if 'Date' in df.columns and not df['Date'].isna().all() else 'N/A'

    best_segment_name, best_segment_amt, best_segment_pct = 'N/A', 0, 0
    if 'Segments' in df.columns and not df.empty:
        segment_summary = df.groupby('Segments')['Net Amt'].sum().reset_index()
        if not segment_summary.empty:
            best_s = segment_summary.sort_values('Net Amt', ascending=False).iloc[0]
            best_segment_name = best_s['Segments']
            best_segment_amt = best_s['Net Amt']
            best_segment_pct = (best_segment_amt / total_net_amt * 100) if total_net_amt > 0 else 0

    best_branch_name, best_branch_amt, best_branch_pct = 'N/A', 0, 0
    if 'Branch Name' in df.columns and not df.empty:
        branch_summary = df.groupby('Branch Name')['Net Amt'].sum().reset_index()
        if not branch_summary.empty:
            best_b = branch_summary.sort_values('Net Amt', ascending=False).iloc[0]
            best_branch_name = best_b['Branch Name']
            best_branch_amt = best_b['Net Amt']
            best_branch_pct = (best_branch_amt / total_net_amt * 100) if total_net_amt > 0 else 0

    # ROW 1
    cols1 = st.columns(5)
    cols1[0].metric('Total Transactions Recorded', f'{total_transactions:,}')
    cols1[1].metric('Total Transaction Amount', human_readable_amount(total_net_amt))
    cols1[2].metric('Average Transaction Value', human_readable_amount(average_transaction))
    cols1[3].metric('Highest Single Transaction Value', human_readable_amount(highest_transaction), f"{highest_pct:.2f}% of Total Amount")
    cols1[4].metric('Lowest Single Transaction Value', human_readable_amount(lowest_transaction), f"-{lowest_pct:.2f}% of Total Amount")

    st.markdown('---')
    
    # ROW 2
    cols2 = st.columns(4)
    cols2[0].metric('PS Count', f'{ps_count:,}', f"{ps_count_pct:.1f}%")
    cols2[1].metric('Total PS Amount', human_readable_amount(ps_amount), f"{ps_amt_pct:.1f}%")
    cols2[2].metric('PB Count', f'{pb_count:,}', f"-{pb_count_pct:.1f}%")
    cols2[3].metric('Total PB Amount', human_readable_amount(pb_amount), f"-{pb_amt_pct:.1f}%")
    
    st.markdown('---')
    
    # ROW 3
    cols3 = st.columns(3)
    cols3[0].metric('Date Range', date_range)
    cols3[1].metric('Best Segment', f"{best_segment_name} | {human_readable_amount(best_segment_amt)}", f"{best_segment_pct:.1f}% of Total Amount")
    cols3[2].metric('Best Branch', f"{best_branch_name} | {human_readable_amount(best_branch_amt)}", f"{best_branch_pct:.1f}% of Total Amount")


def render_overall_highlights(df: pd.DataFrame):
    if 'Date' not in df.columns or df['Date'].isna().all():
        st.warning('Date field is missing or invalid for trend analysis.')
        return

    col_title, col_toggle = st.columns([3, 1])
    with col_title:
        st.markdown('### Transaction Trend Highlights')
    with col_toggle:
        trend_agg = st.radio(
            'Select Aggregation:', 
            ['DAILY', 'WEEKLY'], 
            horizontal=True, 
            key='home_trend_agg',
            label_visibility='collapsed'
        )

    if trend_agg == 'DAILY':
        agg_df = (
            df.groupby(df['Date'].dt.date)
            .agg(Transaction_Count=('Net Amt', 'size'), Transaction_Amount=('Net Amt', 'sum'))
            .reset_index()
        )
        agg_df.rename(columns={'Date': 'Time'}, inplace=True)
        time_label = 'Day'
    else:
        if 'Week' in df.columns:
            agg_df = (
                df.groupby('Week')
                .agg(Transaction_Count=('Net Amt', 'size'), Transaction_Amount=('Net Amt', 'sum'))
                .reset_index()
            )
            agg_df.rename(columns={'Week': 'Time'}, inplace=True)
        else:
            agg_df = (
                df.groupby(pd.Grouper(key='Date', freq='W-MON'))
                .agg(Transaction_Count=('Net Amt', 'size'), Transaction_Amount=('Net Amt', 'sum'))
                .reset_index()
            )
            agg_df['Date'] = agg_df['Date'].dt.date
            agg_df.rename(columns={'Date': 'Time'}, inplace=True)
        time_label = 'Week'

    time_amount = agg_df.sort_values('Transaction_Amount', ascending=False)
    time_count = agg_df.sort_values('Transaction_Count', ascending=False)

    highest_amount_time = time_amount.iloc[0] if not time_amount.empty else None
    lowest_amount_time = time_amount.iloc[-1] if not time_amount.empty else None
    highest_count_time = time_count.iloc[0] if not time_count.empty else None
    lowest_count_time = time_count.iloc[-1] if not time_count.empty else None

    def format_time(t):
        if hasattr(t, 'strftime'):
            return t.strftime('%Y-%m-%d')
        return str(t)

    cols = st.columns(4)
    cols[0].metric(f'Highest Amount {time_label}', format_time(highest_amount_time['Time']) if highest_amount_time is not None else 'N/A', human_readable_amount(highest_amount_time['Transaction_Amount']) if highest_amount_time is not None else '0')
    cols[1].metric(f'Lowest Amount {time_label}', format_time(lowest_amount_time['Time']) if lowest_amount_time is not None else 'N/A', human_readable_amount(lowest_amount_time['Transaction_Amount']) if lowest_amount_time is not None else '0')
    cols[2].metric(f'Highest Transaction {time_label}', format_time(highest_count_time['Time']) if highest_count_time is not None else 'N/A', int(highest_count_time['Transaction_Count']) if highest_count_time is not None else 0)
    cols[3].metric(f'Lowest Transaction {time_label}', format_time(lowest_count_time['Time']) if lowest_count_time is not None else 'N/A', int(lowest_count_time['Transaction_Count']) if lowest_count_time is not None else 0)

    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.plotly_chart(plot_trend(agg_df, 'Time', 'Transaction_Amount', f'{time_label.capitalize()} Transaction Amount Trend'), use_container_width=True)
    with chart_col2:
        st.plotly_chart(plot_trend(agg_df, 'Time', 'Transaction_Count', f'{time_label.capitalize()} Transaction Count Trend'), use_container_width=True)


def render_breakdowns(df: pd.DataFrame):
    col_title, col_toggle = st.columns([3, 1])
    with col_title:
        st.markdown('### Breakdowns')
    with col_toggle:
        metric_agg = st.radio(
            'Select Breakdown Metric:', 
            ['NET AMOUNT', 'COUNT'], 
            horizontal=True, 
            key='home_breakdowns_agg',
            label_visibility='collapsed'
        )

    is_count = (metric_agg == 'COUNT')
    agg_col = 'Count' if is_count else 'Net Amt'
    
    def get_agg_data(df_sub, group_col):
        if group_col not in df_sub.columns:
            return pd.DataFrame(columns=[group_col, 'Count', 'Net Amt'])
        res = df_sub.groupby(group_col).agg(
            Count=('Net Amt', 'size'),
            Net_Amt=('Net Amt', 'sum')
        ).reset_index()
        res.rename(columns={'Net_Amt': 'Net Amt'}, inplace=True)
        
        sort_col = 'Count' if is_count else 'Net Amt'
        return res.sort_values(sort_col, ascending=False)
            
    def render_custom_pie(df_plot, names, title):
        df_plot['Formatted Amt'] = df_plot['Net Amt'].apply(human_readable_amount)
        
        fig = px.pie(
            df_plot,
            values=agg_col,
            names=names,
            title=title,
            hole=0.4,
            custom_data=['Count', 'Formatted Amt']
        )
        
        hovertemplate = f'<b>%{{label}}</b><br>Count: %{{customdata[0]:,}}<br>Net Amt: %{{customdata[1]}}<br>Share: %{{percent}}<extra></extra>'
            
        fig.update_traces(
            hovertemplate=hovertemplate,
            textinfo='percent+label',
            textposition='outside'
        )
        fig.update_layout(
            margin=dict(t=60, b=20, l=20, r=20),
            showlegend=False
        )
        try:
            return apply_enterprise_chart_style(fig)
        except Exception:
            return fig

    row1_col1, row1_col2 = st.columns(2)
    with row1_col1:
        if 'Purpose' in df.columns:
            purp_agg = df.groupby('Purpose').agg(
                Count=('Net Amt', 'size'),
                Net_Amt=('Net Amt', 'sum')
            ).reset_index()
            purp_agg.rename(columns={'Net_Amt': 'Net Amt'}, inplace=True)
            
            purp_agg = purp_agg.sort_values(agg_col, ascending=False)
            total_val = purp_agg[agg_col].sum()
            purp_agg['Percentage'] = (purp_agg[agg_col] / total_val * 100) if total_val > 0 else 0
            
            threshold = st.number_input('Enter Threshold %', min_value=0.0, max_value=100.0, value=1.0, step=0.5, key='purpose_thresh')
            
            below_thresh = purp_agg['Percentage'] < threshold
            others_df = purp_agg[below_thresh].copy()
            main_df = purp_agg[~below_thresh].copy()
            
            if not others_df.empty:
                others_row = pd.DataFrame([{
                    'Purpose': 'Others',
                    'Count': others_df['Count'].sum(),
                    'Net Amt': others_df['Net Amt'].sum(),
                    'Percentage': others_df['Percentage'].sum()
                }])
                plot_df = pd.concat([main_df, others_row], ignore_index=True)
            else:
                plot_df = main_df.copy()
                
            title = f'Purpose-wise {"Transaction Count" if is_count else "Amount"} Share'
            
            plot_df['Formatted Net Amt'] = plot_df['Net Amt'].apply(human_readable_amount)
            fig = px.pie(
                plot_df,
                values=agg_col,
                names='Purpose',
                title=title,
                hole=0.4,
                custom_data=['Count', 'Formatted Net Amt']
            )
            
            fig.update_traces(
                hovertemplate='<b>%{label}</b><br>Count: %{customdata[0]:,}<br>Net Amount: %{customdata[1]}<br>Percentage Share: %{percent}<extra></extra>',
                textinfo='percent+label',
                textposition='outside'
            )
            fig.update_layout(
                margin=dict(t=50, b=20, l=20, r=20),
                showlegend=False
            )
            try:
                fig = apply_enterprise_chart_style(fig)
            except Exception:
                pass
                
            st.plotly_chart(fig, use_container_width=True)
            
            st.markdown("#### Purpose Wise Breakdown")
            purp_agg['is_other'] = purp_agg['Percentage'] < threshold
            total_count = purp_agg['Count'].sum()
            total_amount = purp_agg['Net Amt'].sum()
            purp_agg['% Count'] = (purp_agg['Count'] / total_count * 100) if total_count > 0 else 0
            purp_agg['% Net Amount'] = (purp_agg['Net Amt'] / total_amount * 100) if total_amount > 0 else 0

            def highlight_others(row):
                return ['background-color: #fafafa' if row['is_other'] else '' for _ in row.index]

            display_df = purp_agg[['Purpose', 'Count', '% Count', 'Net Amt', '% Net Amount', 'is_other']].copy()
            total_row = pd.DataFrame({
                'Purpose': ['**TOTAL**'], 'Count': [total_count], '% Count': [100.0],
                'Net Amt': [total_amount], '% Net Amount': [100.0], 'is_other': [False]
            })
            display_df = pd.concat([display_df, total_row], ignore_index=True)

            st.dataframe(
                display_df.style.apply(highlight_others, axis=1)
                              .format({
                                  'Count': '{:,.0f}', '% Count': '{:.2f}%',
                                  'Net Amt': lambda x: human_readable_amount(x), '% Net Amount': '{:.2f}%'
                              })
                              .hide(axis='columns', subset=['is_other']),
                use_container_width=True, hide_index=True
            )
            st.info("NOTE: Rows highlighted in gray are grouped into the 'Others' category in the chart above.")

    with row1_col2:
        if 'Product' in df.columns:
            product_summary = get_agg_data(df, 'Product')
            title = f'Product-wise {"Transaction Count" if is_count else "Amount"} Summary'
            st.plotly_chart(render_custom_pie(product_summary, 'Product', title), use_container_width=True)

            st.markdown("#### Product Wise Breakdown")
            total_count = product_summary['Count'].sum()
            total_amount = product_summary['Net Amt'].sum()
            prod_breakdown = product_summary.copy()
            prod_breakdown['% Count'] = (prod_breakdown['Count'] / total_count * 100) if total_count > 0 else 0
            prod_breakdown['% Net Amount'] = (prod_breakdown['Net Amt'] / total_amount * 100) if total_amount > 0 else 0

            total_row = pd.DataFrame({
                'Product': ['**TOTAL**'],
                'Count': [total_count],
                '% Count': [100.0],
                'Net Amt': [total_amount],
                '% Net Amount': [100.0]
            })
            prod_display = pd.concat([prod_breakdown, total_row], ignore_index=True)

            st.dataframe(
                prod_display[['Product', 'Count', '% Count', 'Net Amt', '% Net Amount']].style.format({
                    'Count': '{:,.0f}', '% Count': '{:.2f}%',
                    'Net Amt': lambda x: human_readable_amount(x), '% Net Amount': '{:.2f}%'
                }),
                use_container_width=True, hide_index=True
            )

    row2_col1, row2_col2 = st.columns(2)
    with row2_col1:
        branch_field = 'Branch Name' if 'Branch Name' in df.columns else 'Branch'
        if branch_field in df.columns:
            branch_summary = get_agg_data(df, branch_field).head(15)
            title = f'Branch-wise Transaction {"Count" if is_count else "Amount"}'
            
            branch_summary['Formatted Amt'] = branch_summary['Net Amt'].apply(human_readable_amount)
            text_col_val = branch_summary['Formatted Amt'] if not is_count else branch_summary['Count'].apply(lambda x: f'{x:,}')

            fig_branch = px.bar(
                branch_summary, x=agg_col, y=branch_field, orientation='h', title=title,
                text=text_col_val, custom_data=['Count', 'Formatted Amt']
            )
            fig_branch.update_traces(
                textposition='outside',
                hovertemplate=f'<b>%{{y}}</b><br>Count: %{{customdata[0]:,}}<br>Net Amount: %{{customdata[1]}}<extra></extra>'
            )
            fig_branch.update_layout(yaxis={'categoryorder':'total ascending'})
            try:
                fig_branch = apply_enterprise_chart_style(fig_branch)
            except Exception: pass
            st.plotly_chart(fig_branch, use_container_width=True)
            
    with row2_col2:
        if 'Visiting Country' in df.columns:
            country_summary = get_agg_data(df, 'Visiting Country').head(15)
            title = f'Visiting Country-wise Transaction {"Count" if is_count else "Amount"}'

            country_summary['Formatted Amt'] = country_summary['Net Amt'].apply(human_readable_amount)
            text_col_val = country_summary['Formatted Amt'] if not is_count else country_summary['Count'].apply(lambda x: f'{x:,}')

            fig_country = px.bar(
                country_summary, x=agg_col, y='Visiting Country', orientation='h', title=title,
                text=text_col_val, custom_data=['Count', 'Formatted Amt']
            )
            fig_country.update_traces(
                textposition='outside',
                hovertemplate=f'<b>%{{y}}</b><br>Count: %{{customdata[0]:,}}<br>Net Amount: %{{customdata[1]}}<extra></extra>'
            )
            fig_country.update_layout(yaxis={'categoryorder':'total ascending'})
            try:
                fig_country = apply_enterprise_chart_style(fig_country)
            except Exception: pass
            st.plotly_chart(fig_country, use_container_width=True)


def render_home_page(filtered_df: pd.DataFrame, risk_df: pd.DataFrame, risk_flags: list[str]):
    st.title('Home Page')
    render_kpi_cards(filtered_df)
    build_download_button(filtered_df)
    st.markdown('---')
    render_overall_highlights(filtered_df)
    st.markdown('---')
    render_breakdowns(filtered_df)
    st.markdown('---')
    st.subheader('Top Transactions')
    render_table_with_options(filtered_df.sort_values('Net Amt', ascending=False), key_prefix='pages_top_transactions')