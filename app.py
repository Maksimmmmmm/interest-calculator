import streamlit as st
import pandas as pd
from datetime import datetime, date
import math

# ------------------- 内置历史利率数据（简化版）-------------------
# 基准利率 (1991-2019.8.19) - 仅列出主要调整点，取1-3年期
BENCHMARK_RATES = [
    (date(1991,4,21), date(1999,6,9),   8.82),
    (date(1999,6,10), date(2002,2,20),  5.94),
    (date(2002,2,21), date(2004,10,28), 5.49),
    (date(2004,10,29), date(2006,4,27), 5.76),
    (date(2006,4,28), date(2006,8,18),  6.03),
    (date(2006,8,19), date(2007,3,17),  6.30),
    (date(2007,3,18), date(2007,5,18),  6.39),
    (date(2007,5,19), date(2007,7,20),  6.57),
    (date(2007,7,21), date(2007,8,21),  6.84),
    (date(2007,8,22), date(2007,9,14),  7.02),
    (date(2007,9,15), date(2007,12,20), 7.29),
    (date(2007,12,21), date(2008,9,15), 7.47),
    (date(2008,9,16), date(2008,10,8),  7.20),
    (date(2008,10,9), date(2008,10,29), 6.93),
    (date(2008,10,30), date(2008,11,26), 6.66),
    (date(2008,11,27), date(2008,12,22), 5.67),
    (date(2008,12,23), date(2010,10,19), 5.40),
    (date(2010,10,20), date(2010,12,25), 5.56),
    (date(2010,12,26), date(2011,2,8),  5.85),
    (date(2011,2,9), date(2011,4,5),    6.10),
    (date(2011,4,6), date(2011,7,6),    6.40),
    (date(2011,7,7), date(2012,6,7),    6.65),
    (date(2012,6,8), date(2012,7,5),    6.31),
    (date(2012,7,6), date(2014,11,21),  6.15),
    (date(2014,11,22), date(2015,3,1),  5.60),
    (date(2015,3,1), date(2015,5,10),   5.35),
    (date(2015,5,11), date(2015,6,27),  5.25),
    (date(2015,6,28), date(2015,8,25),  5.00),
    (date(2015,8,26), date(2015,10,23), 4.85),
    (date(2015,10,24), date(2019,8,19), 4.35),
]

# LPR (2019.8.20 至今) - 每月20日更新，这里列出主要变化点，取1年期
LPR_RATES = [
    (date(2019,8,20), date(2019,9,19), 4.25),
    (date(2019,9,20), date(2019,10,20), 4.20),
    (date(2019,10,21), date(2019,11,19), 4.20),
    (date(2019,11,20), date(2019,12,19), 4.15),
    (date(2019,12,20), date(2020,2,19), 4.15),
    (date(2020,2,20), date(2020,3,19), 4.05),
    (date(2020,3,20), date(2020,4,19), 4.05),
    (date(2020,4,20), date(2021,11,30), 3.85),
    (date(2021,12,1), date(2022,1,19), 3.80),
    (date(2022,1,20), date(2022,8,21), 3.70),
    (date(2022,8,22), date(2023,6,19), 3.65),
    (date(2023,6,20), date(2023,8,20), 3.55),
    (date(2023,8,21), date(2024,2,19), 3.45),
    (date(2024,2,20), date(2024,7,21), 3.45),
    (date(2024,7,22), date(2024,10,20), 3.35),
    (date(2024,10,21), date(2025,1,19), 3.10),
    (date(2025,1,20), date(2025,3,19), 3.10),
    (date(2025,3,20), date(2026,1,19), 3.10),
    (date(2026,1,20), date(2026,2,19), 3.10),
    (date(2026,2,20), date(2026,12,31), 3.10),
]

def get_benchmark_rate(d):
    """获取给定日期适用的贷款基准利率（年利率%，小数形式）"""
    if d < date(1991,4,21):
        return 0.0
    for start, end, rate in BENCHMARK_RATES:
        if start <= d <= end:
            return rate / 100
    return 0.0435

def get_lpr(d):
    """获取给定日期适用的1年期LPR（年利率%，小数形式）"""
    if d < date(2019,8,20):
        return None
    for start, end, rate in LPR_RATES:
        if start <= d <= end:
            return rate / 100
    return LPR_RATES[-1][2] / 100

# ------------------- 核心计算函数 -------------------
class Loan:
    def __init__(self, loan_id, date, principal, contract_rate, due_date=None, overdue_rate=None):
        self.id = loan_id
        self.date = date
        self.principal = principal
        self.contract_rate = contract_rate
        self.due_date = due_date if due_date else date
        self.overdue_rate = overdue_rate
        self.remaining_principal = principal
        self.accrued_interest = 0.0
        self.total_interest_paid = 0.0
        self.total_principal_paid = 0.0
        self.closed = False

    def __repr__(self):
        return f"Loan({self.id}, {self.date}, 剩余{self.remaining_principal:.2f}, 利息{self.accrued_interest:.2f})"

def get_interest_rate(loan, d):
    """返回在日期d适用的年利率（小数），考虑期内/逾期及上限"""
    if d <= loan.due_date:
        return loan.contract_rate
    else:
        if d < date(2020,8,20):
            max_rate = 0.24
        else:
            lpr_at_start = get_lpr(loan.date)
            if lpr_at_start is None:
                lpr_at_start = 0.0425
            max_rate = lpr_at_start * 4
        if loan.overdue_rate is not None:
            return min(loan.overdue_rate, max_rate)
        else:
            return max_rate

def interest_for_period(loan, start, end):
    """计算 loan 在 [start, end) 时间段内产生的单利"""
    if start >= end or loan.remaining_principal <= 0:
        return 0.0
    points = {start, end}
    if loan.due_date and start < loan.due_date < end:
        points.add(loan.due_date)
    switch1 = date(2019,8,20)
    if start < switch1 < end:
        points.add(switch1)
    switch2 = date(2020,8,20)
    if start < switch2 < end:
        points.add(switch2)
    points = sorted(points)

    total = 0.0
    for i in range(len(points)-1):
        sub_start = points[i]
        sub_end = points[i+1]
        days = (sub_end - sub_start).days
        if days <= 0:
            continue
        rate = get_interest_rate(loan, sub_start)
        interest = loan.remaining_principal * rate * days / 365
        total += interest
    return total

def apply_repayment(amount, loans, order_rule='正序', internal_rule='先息后本', target_loan_id=None):
    remaining = amount
    if target_loan_id:
        target_loans = [loan for loan in loans if loan.id == target_loan_id]
        if not target_loans:
            return amount
        sorted_loans = target_loans
    else:
        if order_rule == '正序':
            sorted_loans = sorted(loans, key=lambda x: x.date)
        elif order_rule == '倒序':
            sorted_loans = sorted(loans, key=lambda x: x.date, reverse=True)
        elif order_rule == '按到期日':
            sorted_loans = sorted(loans, key=lambda x: (x.due_date, x.date))
        else:
            sorted_loans = loans

    for loan in sorted_loans:
        if remaining <= 0 or loan.closed:
            continue
        if internal_rule == '先息后本':
            if loan.accrued_interest > 0:
                pay_interest = min(loan.accrued_interest, remaining)
                loan.accrued_interest -= pay_interest
                remaining -= pay_interest
                loan.total_interest_paid += pay_interest
            if remaining > 0 and loan.remaining_principal > 0:
                pay_principal = min(loan.remaining_principal, remaining)
                loan.remaining_principal -= pay_principal
                remaining -= pay_principal
                loan.total_principal_paid += pay_principal
        else:
            if loan.remaining_principal > 0:
                pay_principal = min(loan.remaining_principal, remaining)
                loan.remaining_principal -= pay_principal
                remaining -= pay_principal
                loan.total_principal_paid += pay_principal
            if remaining > 0 and loan.accrued_interest > 0:
                pay_interest = min(loan.accrued_interest, remaining)
                loan.accrued_interest -= pay_interest
                remaining -= pay_interest
                loan.total_interest_paid += pay_interest
        if loan.remaining_principal == 0 and loan.accrued_interest == 0:
            loan.closed = True
    return remaining

def calculate(loans, repayments, end_date, order_rule='正序', internal_rule='先息后本'):
    events = []
    for loan in loans:
        events.append(('loan', loan.date, loan))
    for r in repayments:
        events.append(('repay', r[0], r))
    events.sort(key=lambda x: x[1])

    current_date = events[0][1]
    active_loans = []

    # 用于记录历史状态和事件日志
    history = []      # 每个事件后的全局状态
    event_log = []    # 事件描述

    for event in events:
        # 1. 先计算从 current_date 到事件日期的利息
        if event[1] > current_date:
            for loan in active_loans:
                if not loan.closed:
                    interest = interest_for_period(loan, current_date, event[1])
                    loan.accrued_interest += interest
        current_date = event[1]

        # 2. 处理事件
        if event[0] == 'loan':
            new_loan = event[2]
            active_loans.append(new_loan)
            active_loans.sort(key=lambda x: x.date)
            # 记录事件日志
            desc = f"借款 {new_loan.id}，本金 {new_loan.principal:,.2f}，利率 {new_loan.contract_rate*100:.2f}%"
            event_log.append({'日期': current_date, '事件类型': '借款', '描述': desc})
        else:  # repay
            repay_date, repay_amount, target_id = event[2]
            remaining = apply_repayment(repay_amount, active_loans, order_rule, internal_rule, target_id)
            # 记录事件日志
            target_str = f" (指定 {target_id})" if target_id else ""
            desc = f"还款 {repay_amount:,.2f}{target_str}，剩余未分配 {remaining:,.2f}"
            event_log.append({'日期': current_date, '事件类型': '还款', '描述': desc})
            if remaining > 0:
                # 可以额外记录超额还款信息
                pass

        # 记录当前状态
        total_principal = sum(l.remaining_principal for l in active_loans if not l.closed)
        total_interest = sum(l.accrued_interest for l in active_loans if not l.closed)
        history.append({
            '日期': current_date,
            '剩余本金': total_principal,
            '剩余利息': total_interest,
            '总剩余': total_principal + total_interest
        })

    # 计算到最后截止日期
    if end_date > current_date:
        for loan in active_loans:
            if not loan.closed:
                interest = interest_for_period(loan, current_date, end_date)
                loan.accrued_interest += interest
        # 记录截止日期的最终状态
        total_principal = sum(l.remaining_principal for l in active_loans if not l.closed)
        total_interest = sum(l.accrued_interest for l in active_loans if not l.closed)
        history.append({
            '日期': end_date,
            '剩余本金': total_principal,
            '剩余利息': total_interest,
            '总剩余': total_principal + total_interest
        })
        event_log.append({'日期': end_date, '事件类型': '截止', '描述': f'计算至截止日期 {end_date}'})

    # 汇总信息（与原来相同）
    total_principal_remaining = sum(l.remaining_principal for l in active_loans if not l.closed)
    total_interest_remaining = sum(l.accrued_interest for l in active_loans if not l.closed)
    total_principal_paid = sum(l.total_principal_paid for l in loans)
    total_interest_paid = sum(l.total_interest_paid for l in loans)

    # 将历史记录转换为 DataFrame
    history_df = pd.DataFrame(history)
    event_log_df = pd.DataFrame(event_log)

    return {
        '截止日期': end_date,
        '剩余本金总额': total_principal_remaining,
        '未付利息总额': total_interest_remaining,
        '已还本金总额': total_principal_paid,
        '已还利息总额': total_interest_paid,
        '借款明细': [(l.id, l.date, l.principal, l.remaining_principal, l.accrued_interest, l.closed) for l in loans],
        '历史数据': history_df,
        '事件日志': event_log_df
    }

# ------------------- Streamlit 界面 -------------------
st.set_page_config(page_title="民间借贷利息计算器", layout="wide")
st.title("📊 民间借贷利息计算器（支持多笔借款、多次还款）")

with st.sidebar:
    st.header("⚙️ 计算参数")
    end_date = st.date_input("计算截止日期", value=date.today())
    order_rule = st.selectbox("还款顺序（多笔借款）", ["正序", "倒序", "按到期日"])
    internal_rule = st.selectbox("单笔借款内部冲抵", ["先息后本", "先本后息"])

st.header("💰 借款记录")
loan_data = []
num_loans = st.number_input("借款笔数", min_value=1, max_value=10, value=1, step=1)
cols = st.columns([1,2,2,2,2,1])
cols[0].write("编号")
cols[1].write("借款日期")
cols[2].write("本金")
cols[3].write("约定年利率(%)")
cols[4].write("到期日")
cols[5].write("约定逾期利率(%) (可选)")

for i in range(int(num_loans)):
    cols = st.columns([1,2,2,2,2,1])
    loan_id = cols[0].text_input("ID", value=f"L{i+1:03d}", key=f"loan_id_{i}", label_visibility="collapsed")
    loan_date = cols[1].date_input("借款日", value=date(2023,1,1), key=f"loan_date_{i}", label_visibility="collapsed")
    principal = cols[2].number_input("本金", min_value=0.0, value=100000.0, step=1000.0, key=f"principal_{i}", label_visibility="collapsed")
    contract_rate = cols[3].number_input("约定年利率%", min_value=0.0, max_value=100.0, value=15.0, step=0.1, key=f"rate_{i}", label_visibility="collapsed") / 100
    due_date = cols[4].date_input("到期日", value=loan_date, key=f"due_{i}", label_visibility="collapsed")
    overdue_rate = cols[5].number_input("逾期利率%", min_value=0.0, max_value=100.0, value=0.0, step=0.1, key=f"overdue_{i}", label_visibility="collapsed")
    overdue_rate = overdue_rate / 100 if overdue_rate > 0 else None
    loan_data.append((loan_id, loan_date, principal, contract_rate, due_date, overdue_rate))

st.header("💸 还款记录")
repayment_data = []
num_reps = st.number_input("还款笔数", min_value=0, max_value=20, value=1, step=1)
cols = st.columns([2,2,2,2])
cols[0].write("还款日期")
cols[1].write("金额")
cols[2].write("指定借款编号（可选）")
cols[3].write("备注（可选）")

for i in range(int(num_reps)):
    cols = st.columns([2,2,2,2])
    repay_date = cols[0].date_input("还款日", value=date.today(), key=f"repay_date_{i}", label_visibility="collapsed")
    amount = cols[1].number_input("金额", min_value=0.0, value=0.0, step=1000.0, key=f"repay_amount_{i}", label_visibility="collapsed")
    target_id = cols[2].text_input("指定借款编号", value="", key=f"target_{i}", label_visibility="collapsed")
    repayment_data.append((repay_date, amount, target_id if target_id else None))

if st.button("🧮 开始计算利息", type="primary"):
    loans = []
    for d in loan_data:
        loan = Loan(d[0], d[1], d[2], d[3], d[4], d[5])
        loans.append(loan)

    reps = [(r[0], r[1], r[2]) for r in repayment_data if r[1] > 0]

    result = calculate(loans, reps, end_date, order_rule, internal_rule)

    st.header("📋 计算结果")
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("计算截止日期", result['截止日期'].strftime("%Y-%m-%d"))
    col2.metric("剩余本金总额", f"{result['剩余本金总额']:,.2f}")
    col3.metric("未付利息总额", f"{result['未付利息总额']:,.2f}")
    col4.metric("已还本金总额", f"{result['已还本金总额']:,.2f}")
    col5.metric("已还利息总额", f"{result['已还利息总额']:,.2f}")

    st.subheader("📌 各笔借款明细")
    df = pd.DataFrame(result['借款明细'], columns=['编号', '借款日', '初始本金', '剩余本金', '未付利息', '已结清'])
    df['借款日'] = pd.to_datetime(df['借款日']).dt.date
    df['初始本金'] = df['初始本金'].map('{:,.2f}'.format)
    df['剩余本金'] = df['剩余本金'].map('{:,.2f}'.format)
    df['未付利息'] = df['未付利息'].map('{:,.2f}'.format)
    st.dataframe(df, use_container_width=True)

    # 新增：历史趋势图
    st.subheader("📈 剩余金额变化趋势")
    if not result['历史数据'].empty:
        hist_df = result['历史数据'].copy()
        hist_df['日期'] = pd.to_datetime(hist_df['日期'])
        hist_df.set_index('日期', inplace=True)
        st.line_chart(hist_df[['剩余本金', '剩余利息', '总剩余']])

    # 新增：事件日志
    st.subheader("📝 计算过程明细")
    if not result['事件日志'].empty:
        log_df = result['事件日志']
        log_df['日期'] = pd.to_datetime(log_df['日期']).dt.date
        st.dataframe(log_df, use_container_width=True, hide_index=True)