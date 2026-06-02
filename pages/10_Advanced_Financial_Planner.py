"""
MFunds AI - Advanced Financial Planner
Comprehensive financial planning with profile-based recommendations and return projections
"""
import streamlit as st
from loguru import logger
from src.search_client import AzureSearchClient
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path

try:
    from src.foundry_client_v2 import FoundryAgentClientV2
    FOUNDRY_AVAILABLE = True
except Exception as e:
    logger.warning(f"Foundry client not available: {e}")
    FOUNDRY_AVAILABLE = False

# Page config
st.set_page_config(
    page_title="MFunds AI - Advanced Financial Planner",
    page_icon="💰",
    layout="wide"
)

from src.ui_utils import load_css, render_sidebar_nav
load_css()
render_sidebar_nav()

# Initialize Azure Search
@st.cache_resource
def get_search():
    return AzureSearchClient()

@st.cache_resource
def get_agent():
    if not FOUNDRY_AVAILABLE:
        return None
    try:
        return FoundryAgentClientV2()
    except Exception as e:
        logger.error(f"Failed to initialize Foundry agent: {e}")
        return None

search = get_search()
agent = get_agent()

def calculate_sip_future_value(monthly_investment, annual_return_rate, years):
    """Calculate future value of SIP investment"""
    monthly_rate = annual_return_rate / 12 / 100
    months = years * 12
    
    if monthly_rate == 0:
        return monthly_investment * months
    
    # FV = P × [{(1 + r)^n - 1} / r] × (1 + r)
    future_value = monthly_investment * (((1 + monthly_rate) ** months - 1) / monthly_rate) * (1 + monthly_rate)
    return future_value

def calculate_corpus_required(monthly_expenses, years_horizon, annual_inflation_rate=6.0, withdrawal_rate=6.0):
    """
    Calculate corpus required to sustain monthly expenses
    
    Args:
        monthly_expenses: Current or future monthly expenses
        years_horizon: Investment horizon in years
        annual_inflation_rate: Expected inflation rate (default 6%)
        withdrawal_rate: Safe withdrawal rate for retirement (default 6%)
    
    Returns:
        Corpus required
    """
    # If this is current expense, project to future with inflation
    future_monthly_expense = monthly_expenses * ((1 + annual_inflation_rate / 100) ** years_horizon)
    
    # Annual expense needed
    annual_expense = future_monthly_expense * 12
    
    # Corpus = Annual Expense / Withdrawal Rate
    # Using 6% withdrawal rate (conservative for Indian context)
    corpus_required = annual_expense / (withdrawal_rate / 100)
    
    return corpus_required, future_monthly_expense

def get_agent_financial_reasoning(profile_data, portfolio_data, corpus_gap):
    """Get AI agent reasoning on the financial plan"""
    if not agent or not FOUNDRY_AVAILABLE:
        return None
    
    try:
        # Calculate additional monthly investment if needed
        additional_monthly_needed = 0
        if corpus_gap < 0:
            investment_horizon = profile_data['horizon']
            expected_return = portfolio_data['expected_return']
            additional_monthly_needed = abs(corpus_gap) / (investment_horizon * 12) / ((1 + expected_return/100/12) ** (investment_horizon * 12 / 2))
        
        prompt = f"""You are a certified financial planner analyzing a client's investment plan. Provide comprehensive reasoning and recommendations.

**Client Profile:**
- Age: {profile_data['age']} years
- Monthly Income: ₹{profile_data['monthly_income']:,}
- Current Monthly Expenses: ₹{profile_data['current_expenses']:,}
- Future Monthly Expense Requirement: ₹{profile_data['future_expenses']:,} (after {profile_data['horizon']} years)
- Monthly SIP Investment: ₹{profile_data['monthly_investment']:,}
- Investment Horizon: {profile_data['horizon']} years
- Risk Profile: {profile_data['risk_profile']}
- Investment Goal: {', '.join(profile_data['goals'])}

**Current Assets:**
- Existing Corpus: ₹{profile_data.get('current_corpus', 0):,}
- Projected Corpus Value: ₹{profile_data.get('current_corpus_future', 0):,} (after {profile_data['horizon']} years)
- Expected Lump Sum Receipts: ₹{profile_data.get('expected_lump_sum', 0):,}

**Liability Changes:**
- Current Dependents: {profile_data.get('current_dependents', 'Not specified')}
- Future Dependents: {profile_data.get('future_dependents', 'Not specified')}
- Impact: {profile_data.get('dependent_adjustment', 1.0):.0%} expense adjustment factor
{f"- Kids becoming financially independent: reduces future liability" if profile_data.get('current_dependents', 0) > profile_data.get('future_dependents', 0) else ""}

**Investment Analysis:**
- Total New SIP Investment: ₹{portfolio_data['total_invested']:,}
- Expected New Portfolio Value (Realistic): ₹{portfolio_data['expected_value']:,}
- Existing Corpus (Projected): ₹{profile_data.get('current_corpus_future', 0):,}
- **Total Wealth at Horizon**: ₹{portfolio_data['expected_value'] + profile_data.get('current_corpus_future', 0):,}
- Corpus Required for Future Expenses: ₹{profile_data['corpus_required']:,}
- **Net Gap:** ₹{corpus_gap:,} ({'+' if corpus_gap > 0 else ''}surplus/shortfall)
{f"- **Additional Monthly SIP Required:** ₹{additional_monthly_needed:,.0f} (to bridge the gap)" if corpus_gap < 0 else "- **Status:** Investment plan is sufficient"}

**Portfolio Composition:**
- Number of Funds: {portfolio_data['num_funds']}
- Expected Return: {portfolio_data['expected_return']:.1f}% p.a.
- Diversification: {portfolio_data['categories']}

**Your Task as a Financial Planner:**

1. **Comprehensive Corpus Analysis**: 
   - Current corpus of ₹{profile_data.get('current_corpus', 0):,} growing to ₹{profile_data.get('current_corpus_future', 0):,}
   - New SIP investments growing to ₹{portfolio_data['expected_value']:,}
   - Total wealth: ₹{portfolio_data['expected_value'] + profile_data.get('current_corpus_future', 0):,}
   - Against requirement of ₹{profile_data['corpus_required']:,}
   - Gap analysis: ₹{corpus_gap:,}

2. **Dependent Liability Impact**:
   - How dependent changes ({profile_data.get('current_dependents', 0)} → {profile_data.get('future_dependents', 0)}) affect financial planning
   - Kids starting to earn reduces future expense burden
   - Expense adjustment factor: {profile_data.get('dependent_adjustment', 1.0):.0%}

3. **Inflation & Lifestyle Impact**: 
   - Current expenses ₹{profile_data['current_expenses']:,} → Future ₹{profile_data['future_expenses']:,}
   - Inflation @ 6% p.a. impact over {profile_data['horizon']} years
   - Lifestyle adjustments considered

4. **Investment Adequacy**: 
   - Current SIP: ₹{profile_data['monthly_investment']:,}/month
   - Is this sufficient given existing corpus of ₹{profile_data.get('current_corpus', 0):,}?
   {f"- **Gap Alert:** Need additional ₹{additional_monthly_needed:,.0f}/month to meet corpus requirement" if corpus_gap < 0 else "- **Status:** Current SIP is sufficient"}
   {f"- Recommended Total SIP: ₹{profile_data['monthly_investment'] + additional_monthly_needed:,.0f}/month" if corpus_gap < 0 else ""}
   - Alternative: Consider step-up SIP (10-15% annual increase)
   - Can existing corpus be rebalanced for better returns?
   - Can existing corpus be rebalanced for better returns?

5. **Risk & Time Horizon**: 
   - {profile_data['risk_profile']} profile with {profile_data['horizon']}-year horizon
   - Portfolio appropriateness
   - Age {profile_data['age']} consideration (years to retirement: {60 - profile_data['age']})

6. **Holistic Recommendations**:
   - Specific action items with numbers
   - Emergency fund (6 months expenses = ₹{profile_data['current_expenses'] * 6:,})
   - Tax optimization (80C limit ₹1.5L, ELSS benefits)
   - Insurance adequacy (life cover: 10-15x annual income = ₹{profile_data['monthly_income'] * 12 * 10:,})
   - Periodic review schedule
   - Contingency planning (job loss, medical emergency)

7. **Scenario Planning**: 
   - What if returns are 2% lower?
   - What if expenses increase 20%?
   - What if dependent doesn't become independent?
   - Early retirement possibility?

8. **Additional Wealth Factors**:
   - Lump sum receipts expected: ₹{profile_data.get('expected_lump_sum', 0):,}
   - How to deploy lump sums efficiently?

Provide practical, actionable, personalized advice with specific numbers and timelines. Structure your response with clear sections and bullet points. Be encouraging yet realistic."""

        response = agent.send_message(prompt)
        return response
        
    except Exception as e:
        logger.error(f"Agent reasoning error: {e}")
        return None

def calculate_fund_score(fund, category_importance, risk_profile):
    """Calculate a comprehensive score for fund selection"""
    score = 0
    reasons = []
    
    # Return score (40% weight)
    return_3y = fund.get('return_3y', 0) or fund.get('return_1y', 0) or 0
    if return_3y > 20:
        score += 40
        reasons.append(f"Excellent returns ({return_3y:.1f}% p.a.)")
    elif return_3y > 15:
        score += 30
        reasons.append(f"Strong returns ({return_3y:.1f}% p.a.)")
    elif return_3y > 10:
        score += 20
        reasons.append(f"Good returns ({return_3y:.1f}% p.a.)")
    else:
        score += 10
        reasons.append(f"Moderate returns ({return_3y:.1f}% p.a.)")
    
    # Expense ratio (20% weight) - lower is better
    expense_ratio = fund.get('expense_ratio', 2.5)
    if expense_ratio < 0.5:
        score += 20
        reasons.append(f"Very low cost ({expense_ratio:.2f}%)")
    elif expense_ratio < 1.0:
        score += 15
        reasons.append(f"Low cost ({expense_ratio:.2f}%)")
    elif expense_ratio < 1.5:
        score += 10
        reasons.append(f"Moderate cost ({expense_ratio:.2f}%)")
    else:
        score += 5
        reasons.append(f"Higher cost ({expense_ratio:.2f}%)")
    
    # Consistency (20% weight) - check if returns are consistent
    return_1y = fund.get('return_1y', 0)
    return_5y = fund.get('return_5y', 0)
    if return_1y and return_3y and return_5y:
        consistency = abs(return_1y - return_3y) + abs(return_3y - return_5y)
        if consistency < 5:
            score += 20
            reasons.append("Highly consistent performance")
        elif consistency < 10:
            score += 15
            reasons.append("Consistent performance")
        else:
            score += 10
            reasons.append("Variable performance")
    else:
        score += 5
    
    # Direct plan preference (10% weight)
    if 'direct' in fund.get('scheme_name', '').lower():
        score += 10
        reasons.append("Direct plan (lower costs)")
    else:
        score += 5
        reasons.append("Regular plan")
    
    # Category importance (10% weight)
    score += category_importance * 0.1
    
    return score, reasons

def get_fund_recommendations(risk_profile, investment_horizon, search_client):
    """Get fund recommendations based on risk profile with intelligent allocation reasoning"""
    
    # Define strategic allocation based on risk profile and investment horizon
    # Longer horizon allows more equity allocation
    horizon_factor = min(investment_horizon / 10, 1.5)  # Cap at 1.5x
    
    allocation_strategy = {
        "Conservative": {
            "Debt Fund": {"base": 45, "importance": 10},
            "Liquid Fund": {"base": 15, "importance": 5},
            "Hybrid Fund": {"base": 25, "importance": 8},
            "Large Cap Fund": {"base": 12, "importance": 7},
            "Multi Cap Fund": {"base": 3, "importance": 5}
        },
        "Moderate": {
            "Large Cap Fund": {"base": 35, "importance": 10},
            "Multi Cap Fund": {"base": 20, "importance": 9},
            "Hybrid Fund": {"base": 18, "importance": 7},
            "Debt Fund": {"base": 17, "importance": 6},
            "Mid Cap Fund": {"base": 10, "importance": 8}
        },
        "Aggressive": {
            "Large Cap Fund": {"base": 30, "importance": 9},
            "Multi Cap Fund": {"base": 25, "importance": 10},
            "Mid Cap Fund": {"base": 20, "importance": 9},
            "Small Cap Fund": {"base": 15, "importance": 8},
            "Hybrid Fund": {"base": 10, "importance": 5}
        },
        "Growth Focused": {
            "Small Cap Fund": {"base": 30, "importance": 10},
            "Mid Cap Fund": {"base": 30, "importance": 10},
            "Multi Cap Fund": {"base": 20, "importance": 8},
            "Large Cap Fund": {"base": 15, "importance": 7},
            "Sectoral Fund": {"base": 5, "importance": 6}
        }
    }
    
    # Expected returns by risk profile
    expected_returns = {
        "Conservative": {"min": 8, "avg": 10, "max": 12},
        "Moderate": {"min": 10, "avg": 13, "max": 16},
        "Aggressive": {"min": 12, "avg": 15, "max": 20},
        "Growth Focused": {"min": 13, "avg": 17, "max": 25}
    }
    
    strategy = allocation_strategy.get(risk_profile, allocation_strategy["Moderate"])
    
    # Search and score funds for each category
    category_funds = {}
    
    for category, config in strategy.items():
        # Search for funds in this category
        all_funds = search_client.search_funds(category, top=150)
        
        # Filter by category match
        filtered_funds = [
            f for f in all_funds 
            if category.lower() in f.get('category', '').lower()
            and f.get('return_3y') is not None or f.get('return_1y') is not None
        ]
        
        # Score each fund
        scored_funds = []
        for fund in filtered_funds:
            score, reasons = calculate_fund_score(fund, config['importance'], risk_profile)
            fund['score'] = score
            fund['selection_reasons'] = reasons
            scored_funds.append(fund)
        
        # Sort by score
        scored_funds.sort(key=lambda x: x['score'], reverse=True)
        category_funds[category] = scored_funds[:3]  # Keep top 3
    
    # Now intelligently allocate based on fund quality and category importance
    recommended_funds = []
    
    for category, config in strategy.items():
        funds = category_funds.get(category, [])
        if not funds:
            continue
        
        base_allocation = config['base']
        importance = config['importance']
        
        # If we have multiple good funds, distribute allocation based on their scores
        if len(funds) >= 2:
            # Top fund gets 60% of category allocation
            # Second fund gets 40% of category allocation
            top_fund = funds[0]
            second_fund = funds[1]
            
            recommended_funds.append({
                'scheme_name': top_fund.get('scheme_name'),
                'scheme_code': top_fund.get('scheme_code'),
                'category': top_fund.get('category'),
                'amc': top_fund.get('amc'),
                'nav': top_fund.get('nav'),
                'nav_date': top_fund.get('nav_date'),
                'return_1y': top_fund.get('return_1y', 0),
                'return_3y': top_fund.get('return_3y', 0),
                'return_5y': top_fund.get('return_5y', 0),
                'expense_ratio': top_fund.get('expense_ratio', 0),
                'score': top_fund.get('score', 0),
                'reasons': top_fund.get('selection_reasons', []),
                'target_percentage': base_allocation * 0.6,
                'allocation_reasoning': f"Primary {category} allocation - Top performer in category"
            })
            
            recommended_funds.append({
                'scheme_name': second_fund.get('scheme_name'),
                'scheme_code': second_fund.get('scheme_code'),
                'category': second_fund.get('category'),
                'amc': second_fund.get('amc'),
                'nav': second_fund.get('nav'),
                'nav_date': second_fund.get('nav_date'),
                'return_1y': second_fund.get('return_1y', 0),
                'return_3y': second_fund.get('return_3y', 0),
                'return_5y': second_fund.get('return_5y', 0),
                'expense_ratio': second_fund.get('expense_ratio', 0),
                'score': second_fund.get('score', 0),
                'reasons': second_fund.get('selection_reasons', []),
                'target_percentage': base_allocation * 0.4,
                'allocation_reasoning': f"Secondary {category} allocation - Diversification within category"
            })
        else:
            # Only one fund available
            top_fund = funds[0]
            recommended_funds.append({
                'scheme_name': top_fund.get('scheme_name'),
                'scheme_code': top_fund.get('scheme_code'),
                'category': top_fund.get('category'),
                'amc': top_fund.get('amc'),
                'nav': top_fund.get('nav'),
                'nav_date': top_fund.get('nav_date'),
                'return_1y': top_fund.get('return_1y', 0),
                'return_3y': top_fund.get('return_3y', 0),
                'return_5y': top_fund.get('return_5y', 0),
                'expense_ratio': top_fund.get('expense_ratio', 0),
                'score': top_fund.get('score', 0),
                'reasons': top_fund.get('selection_reasons', []),
                'target_percentage': base_allocation,
                'allocation_reasoning': f"Core {category} allocation"
            })
    
    return recommended_funds, expected_returns[risk_profile]

def calculate_portfolio_metrics(allocations, monthly_amount, years):
    """Calculate portfolio metrics and projections"""
    
    # Calculate weighted average returns
    total_percentage = sum(a['percentage'] for a in allocations)
    
    weighted_min_return = sum(
        a['percentage'] * a['min_return'] for a in allocations
    ) / total_percentage
    
    weighted_avg_return = sum(
        a['percentage'] * a['avg_return'] for a in allocations
    ) / total_percentage
    
    weighted_max_return = sum(
        a['percentage'] * a['max_return'] for a in allocations
    ) / total_percentage
    
    # Calculate future values
    total_invested = monthly_amount * years * 12
    
    min_value = calculate_sip_future_value(monthly_amount, weighted_min_return, years)
    avg_value = calculate_sip_future_value(monthly_amount, weighted_avg_return, years)
    max_value = calculate_sip_future_value(monthly_amount, weighted_max_return, years)
    
    return {
        'total_invested': total_invested,
        'min_return': weighted_min_return,
        'avg_return': weighted_avg_return,
        'max_return': weighted_max_return,
        'min_value': min_value,
        'avg_value': avg_value,
        'max_value': max_value,
        'min_gain': min_value - total_invested,
        'avg_gain': avg_value - total_invested,
        'max_gain': max_value - total_invested
    }

# Title
st.markdown('<h1>Advanced Financial Planner</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Profile-Based Investment Planning with Return Projections</p>', unsafe_allow_html=True)
st.markdown("<hr>", unsafe_allow_html=True)

# Create tabs for different sections
tab1, tab2, tab3, tab4 = st.tabs(["Profile & Goals", "Fund Recommendations", "Projections & Analysis", "AI Financial Advisor"])

with tab1:
    st.markdown("## Investor Profile")
    
    col1, col2 = st.columns(2)
    
    with col1:
        age = st.number_input(
            "Your Age",
            min_value=18,
            max_value=80,
            value=30,
            help="Your current age"
        )
        
        employment_status = st.selectbox(
            "Employment Status",
            options=["Salaried", "Self-Employed", "Business Owner", "Retired", "Student"],
            help="Your current employment status"
        )
        
        monthly_income = st.number_input(
            "Monthly Income (₹)",
            min_value=0,
            max_value=10000000,
            value=100000,
            step=10000,
            help="Your monthly income"
        )
        
    with col2:
        investment_goal = st.multiselect(
            "Investment Goals",
            options=[
                "Wealth Creation",
                "Retirement Planning",
                "Child Education",
                "House Purchase",
                "Financial Independence",
                "Tax Saving"
            ],
            default=["Wealth Creation"],
            help="Select your investment objectives"
        )
        
        existing_investments = st.number_input(
            "Existing Investments (₹)",
            min_value=0,
            max_value=100000000,
            value=0,
            step=100000,
            help="Your current investment portfolio value"
        )
        
        financial_obligations = st.selectbox(
            "Financial Obligations",
            options=["None", "Low (Single, No Dependents)", "Medium (Married/Children)", "High (Multiple Dependents)"],
            help="Your financial responsibilities"
        )
    
    st.markdown("---")
    st.markdown("## Investment & Expense Planning")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        monthly_investment = st.number_input(
            "Monthly Investment (₹)",
            min_value=500,
            max_value=1000000,
            value=50000,
            step=5000,
            help="How much you can invest every month"
        )
        
        # Validate investment amount vs income
        if monthly_investment > monthly_income * 0.5:
            st.warning(f"Investment is {(monthly_investment/monthly_income*100):.1f}% of income. Consider keeping it below 50%.")
    
    with col2:
        current_monthly_expenses = st.number_input(
            "Current Monthly Expenses (₹)",
            min_value=0,
            max_value=10000000,
            value=30000,
            step=5000,
            help="Your current monthly household expenses"
        )
        
        # Validate expenses vs income
        expense_ratio = (current_monthly_expenses / monthly_income * 100) if monthly_income > 0 else 0
        if expense_ratio > 70:
            st.warning(f"Expenses are {expense_ratio:.1f}% of income")
    
    with col3:
        investment_horizon = st.slider(
            "Investment Horizon (Years)",
            min_value=1,
            max_value=30,
            value=3,
            help="How long you want to invest"
        )
        
        # Calculate retirement years
        retirement_age = 60
        years_to_retirement = max(0, retirement_age - age)
        if investment_horizon > years_to_retirement:
            st.info(f"{years_to_retirement} years until retirement (age 60)")
    
    with col4:
        # Calculate future expenses with inflation
        inflation_rate = st.slider(
            "Expected Inflation (%)",
            min_value=3.0,
            max_value=10.0,
            value=6.0,
            step=0.5,
            help="Expected annual inflation rate"
        )
        
        future_monthly_expenses = current_monthly_expenses * ((1 + inflation_rate / 100) ** investment_horizon)
        st.metric(
            "Future Monthly Expenses",
            f"₹{future_monthly_expenses:,.0f}",
            help="Expenses after adjusting for inflation"
        )
    
    # Additional expense planning
    st.markdown("### Future Expense Planning")
    
    col1, col2 = st.columns(2)
    
    with col1:
        future_expense_multiplier = st.slider(
            "Lifestyle Adjustment Factor",
            min_value=0.8,
            max_value=2.0,
            value=1.0,
            step=0.1,
            help="Adjust if you expect lifestyle changes (0.8 = downsize, 1.5 = upgrade)"
        )
        
        adjusted_future_expenses = future_monthly_expenses * future_expense_multiplier
        
        st.info(f"""
        **Expense Projection:**
        - Current: ₹{current_monthly_expenses:,}/month
        - Future (with {inflation_rate}% inflation): ₹{future_monthly_expenses:,.0f}/month
        - Adjusted for lifestyle: ₹{adjusted_future_expenses:,.0f}/month
        """)
    
    with col2:
        withdrawal_rate = st.slider(
            "Safe Withdrawal Rate (%)",
            min_value=4.0,
            max_value=8.0,
            value=6.0,
            step=0.5,
            help="Annual withdrawal rate from corpus (4% = conservative, 6% = moderate)"
        )
        
        # Calculate base corpus required
        base_corpus_required, _ = calculate_corpus_required(
            adjusted_future_expenses,
            0,  # Already projected to future
            0,  # No additional inflation
            withdrawal_rate
        )
        
        st.metric(
            "Base Corpus Required",
            f"₹{base_corpus_required:,.0f}",
            help=f"Amount needed to generate ₹{adjusted_future_expenses:,.0f}/month at {withdrawal_rate}% withdrawal rate"
        )
    
    # Current Assets & Future Liabilities Section
    st.markdown("---")
    st.markdown("### Current Corpus Growth & Future Liability Changes")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("**Current Corpus Growth**")
        
        expected_corpus_return = st.slider(
            "Expected Return on Existing Investments (%)",
            min_value=6.0,
            max_value=15.0,
            value=10.0,
            step=0.5,
            help="Expected annual return on your existing ₹{:,.0f} corpus".format(existing_investments)
        )
        
        # Calculate current corpus future value
        current_corpus_future_value = existing_investments * ((1 + expected_corpus_return / 100) ** investment_horizon)
        
        if existing_investments > 0:
            st.success(f"""
            **Corpus Projection:**
            - Current: ₹{existing_investments:,.0f}
            - Future Value: ₹{current_corpus_future_value:,.0f}
            - Growth: ₹{(current_corpus_future_value - existing_investments):,.0f}
            """)
        else:
            st.info("Enter your existing investments in the Profile section above")
    
    with col2:
        st.markdown("**Dependent Liability Changes**")
        
        current_dependents = st.number_input(
            "Current Number of Dependents",
            min_value=0,
            max_value=10,
            value=2,
            step=1,
            help="Spouse, children, parents, etc."
        )
        
        future_dependents = st.number_input(
            f"Dependents After {investment_horizon} Years",
            min_value=0,
            max_value=10,
            value=max(0, current_dependents - 1),
            step=1,
            help="Kids starting to earn, becoming independent, etc."
        )
        
        if future_dependents < current_dependents:
            reduction = current_dependents - future_dependents
            st.info(f"{reduction} dependent(s) becoming independent")
    
    with col3:
        st.markdown("**Other Factors**")
        
        emi_ends_in_years = st.number_input(
            "Loans/EMI Ending In (Years)",
            min_value=0,
            max_value=30,
            value=0,
            step=1,
            help="If you have loans that will be paid off during this period"
        )
        
        expected_lump_sum = st.number_input(
            "Expected Lump Sum Receipts (₹)",
            min_value=0,
            max_value=100000000,
            value=0,
            step=100000,
            help="Inheritance, retirement benefits, property sale, etc."
        )
        
        if emi_ends_in_years > 0 and emi_ends_in_years <= investment_horizon:
            st.info(f"Loans ending in {emi_ends_in_years} years will reduce expenses")
    
    # Calculate adjusted corpus requirement based on dependent changes
    dependent_ratio = future_dependents / current_dependents if current_dependents > 0 else 1.0
    expense_reduction_factor = 0.7 + (0.3 * dependent_ratio)  # Assume 30% expense reduction per dependent
    
    adjusted_corpus_required = base_corpus_required * expense_reduction_factor
    
    # Show adjusted corpus calculation
    st.markdown("#### Adjusted Corpus Calculation")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Base Corpus Required",
            f"₹{base_corpus_required:,.0f}",
            help="Without any adjustments"
        )
    
    with col2:
        st.metric(
            "Dependent Adjustment",
            f"{expense_reduction_factor:.1%}",
            help=f"{current_dependents} → {future_dependents} dependents"
        )
    
    with col3:
        st.metric(
            "Adjusted Corpus Required",
            f"₹{adjusted_corpus_required:,.0f}",
            delta=f"-₹{(base_corpus_required - adjusted_corpus_required):,.0f}" if adjusted_corpus_required < base_corpus_required else None
        )
    
    with col4:
        st.metric(
            "Current Corpus (Projected)",
            f"₹{current_corpus_future_value:,.0f}",
            help=f"Your ₹{existing_investments:,.0f} growing at {expected_corpus_return}%"
        )
    
    # Store in session state
    corpus_required = adjusted_corpus_required
    st.session_state.corpus_required = corpus_required
    st.session_state.current_corpus = existing_investments
    st.session_state.current_corpus_future_value = current_corpus_future_value
    st.session_state.expected_corpus_return = expected_corpus_return
    st.session_state.dependent_adjustment = expense_reduction_factor
    st.session_state.expected_lump_sum = expected_lump_sum
    st.session_state.current_dependents = current_dependents
    st.session_state.future_dependents = future_dependents
    
    st.markdown("---")
    
    # Risk profile section
    col1, col2, col3 = st.columns(3)
    
    with col1:
        risk_tolerance = st.select_slider(
            "Risk Tolerance",
            options=["Very Low", "Low", "Medium", "High", "Very High"],
            value="Medium",
            help="Your comfort level with market volatility"
        )
        
        # Map risk tolerance to profile
        risk_profile_mapping = {
            "Very Low": "Conservative",
            "Low": "Conservative",
            "Medium": "Moderate",
            "High": "Aggressive",
            "Very High": "Growth Focused"
        }
        
        risk_profile = risk_profile_mapping[risk_tolerance]
        st.info(f"**Profile:** {risk_profile}")
    
    with col2:
        market_knowledge = st.selectbox(
            "Market Knowledge",
            options=["Beginner", "Intermediate", "Advanced", "Expert"],
            help="Your understanding of financial markets"
        )
    
    with col3:
        liquidity_need = st.selectbox(
            "Liquidity Requirement",
            options=["Can lock-in completely", "Minimal access needed", "Regular access needed", "High liquidity needed"],
            help="How soon might you need the money"
        )
    
    st.markdown("---")
    
    # Calculate and display profile summary
    st.markdown("## Financial Plan Summary")
    
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    
    with col1:
        st.metric("Monthly SIP", f"₹{monthly_investment:,}")
        st.metric("Period", f"{investment_horizon} years")
    
    with col2:
        total_new_investment = monthly_investment * investment_horizon * 12
        st.metric("Total New Investment", f"₹{total_new_investment:,}")
        st.metric("Risk Profile", risk_profile)
    
    with col3:
        st.metric("Current Corpus", f"₹{existing_investments:,}")
        st.metric("Corpus (Projected)", f"₹{current_corpus_future_value:,.0f}")
    
    with col4:
        st.metric("Current Expenses", f"₹{current_monthly_expenses:,}")
        st.metric("Future Expenses", f"₹{adjusted_future_expenses:,.0f}")
    
    with col5:
        st.metric("Corpus Required", f"₹{corpus_required:,.0f}")
        additional_corpus_needed = max(0, corpus_required - current_corpus_future_value)
        st.metric("Additional Needed", f"₹{additional_corpus_needed:,.0f}")
    
    with col6:
        st.metric(f"Dependents ({current_dependents}→{future_dependents})", f"{expense_reduction_factor:.0%}")
        savings_rate = ((monthly_income - current_monthly_expenses) / monthly_income * 100) if monthly_income > 0 else 0
        st.metric("Savings Rate", f"{savings_rate:.1f}%")
        # Calculate recommended emergency fund
        emergency_fund = monthly_income * 6
        st.metric("Recommended Emergency Fund", f"₹{emergency_fund:,}")
        if existing_investments < emergency_fund:
            st.caption("Build emergency fund first")
        else:
            st.caption("Emergency fund adequate")
    
    # Risk assessment
    st.markdown("### Recommended Strategy")
    
    strategy_text = ""
    if risk_profile == "Conservative":
        strategy_text = "**Conservative Approach**: Focus on capital preservation with 60% debt allocation. Suitable for low-risk tolerance and shorter horizons."
    elif risk_profile == "Moderate":
        strategy_text = "**Balanced Approach**: Mix of 60% equity and 40% debt for moderate growth with manageable risk."
    elif risk_profile == "Aggressive":
        strategy_text = "**Growth-Oriented**: 80% equity allocation for long-term wealth creation. Expect higher volatility."
    else:
        strategy_text = "**Maximum Growth**: 90%+ equity for experienced investors seeking maximum returns over long term."
    
    st.info(strategy_text)

with tab2:
    if st.button("Generate Fund Recommendations", type="primary", use_container_width=True):
        with st.spinner("Analyzing funds and creating optimal portfolio..."):
            
            # Get fund recommendations
            recommended_funds, expected_returns = get_fund_recommendations(
                risk_profile, 
                investment_horizon, 
                search
            )
            
            if not recommended_funds:
                st.error("❌ Unable to find suitable funds. Please try adjusting your criteria.")
                st.stop()
            
            # Normalize percentages
            total_percentage = sum(f['target_percentage'] for f in recommended_funds)
            for fund in recommended_funds:
                fund['percentage'] = (fund['target_percentage'] / total_percentage) * 100
                fund['monthly_amount'] = (fund['percentage'] / 100) * monthly_investment
            
            # Assign expected returns based on historical performance
            allocations = []
            for fund in recommended_funds:
                # Use historical returns to estimate future returns (conservative approach)
                historical_return = fund['return_3y'] or fund['return_1y'] or 12
                
                # Conservative, realistic, optimistic scenarios
                allocations.append({
                    'scheme_name': fund['scheme_name'],
                    'category': fund['category'],
                    'amc': fund['amc'],
                    'nav': fund['nav'],
                    'monthly_amount': fund['monthly_amount'],
                    'percentage': fund['percentage'],
                    'min_return': max(historical_return * 0.6, expected_returns['min']),  # Conservative
                    'avg_return': historical_return,  # Realistic
                    'max_return': min(historical_return * 1.3, expected_returns['max']),  # Optimistic
                    'expense_ratio': fund['expense_ratio'],
                    'score': fund.get('score', 0),
                    'reasons': fund.get('reasons', []),
                    'allocation_reasoning': fund.get('allocation_reasoning', '')
                })
            
            # Store in session state
            st.session_state.allocations = allocations
            st.session_state.monthly_investment = monthly_investment
            st.session_state.investment_horizon = investment_horizon
            st.session_state.risk_profile = risk_profile
            
            # Store expense and corpus data
            st.session_state.current_expenses = current_monthly_expenses
            st.session_state.future_expenses = adjusted_future_expenses
            st.session_state.corpus_required = corpus_required
            st.session_state.inflation_rate = inflation_rate
            st.session_state.withdrawal_rate = withdrawal_rate
            
            # Store profile data for agent reasoning
            st.session_state.profile_data = {
                'age': age,
                'monthly_income': monthly_income,
                'current_expenses': current_monthly_expenses,
                'future_expenses': adjusted_future_expenses,
                'monthly_investment': monthly_investment,
                'horizon': investment_horizon,
                'risk_profile': risk_profile,
                'goals': investment_goal,
                'corpus_required': corpus_required,
                'inflation_rate': inflation_rate,
                'employment': employment_status,
                'current_corpus': st.session_state.get('current_corpus', 0),
                'current_corpus_future': st.session_state.get('current_corpus_future_value', 0),
                'expected_lump_sum': st.session_state.get('expected_lump_sum', 0),
                'current_dependents': st.session_state.get('current_dependents', 0),
                'future_dependents': st.session_state.get('future_dependents', 0),
                'dependent_adjustment': st.session_state.get('dependent_adjustment', 1.0)
            }
            
            # Generate portfolio strategy summary
            category_breakdown = {}
            for alloc in allocations:
                cat = alloc['category']
                category_breakdown[cat] = category_breakdown.get(cat, 0) + alloc['percentage']
            
            st.session_state.category_breakdown = category_breakdown
            
            st.success(f"Generated personalized portfolio with {len(allocations)} carefully selected funds")
    
    # Display recommendations if available
    if 'allocations' in st.session_state:
        allocations = st.session_state.allocations
        risk_profile = st.session_state.get('risk_profile', 'Moderate')
        investment_horizon = st.session_state.get('investment_horizon', 3)
        category_breakdown = st.session_state.get('category_breakdown', {})
        
        st.markdown("## Your Personalized Portfolio")
        
        # Portfolio Strategy Overview
        st.markdown("### Investment Strategy & Reasoning")
        
        # Generate strategy explanation based on risk profile
        strategy_explanations = {
            "Conservative": {
                "approach": "Capital Preservation with Steady Growth",
                "rationale": """
                Your conservative profile prioritizes **capital protection** over aggressive growth. 
                I've allocated heavily towards debt and hybrid funds (60-70%) to provide stability, 
                while maintaining modest equity exposure (30-40%) for long-term growth above inflation.
                """,
                "key_points": [
                    "Majority allocation to fixed-income securities for predictable returns",
                    "Limited equity exposure to high-quality large-cap funds only",
                    "Focus on low-volatility funds with consistent track records",
                    "Suitable for risk-averse investors or near-term goals (1-3 years)"
                ]
            },
            "Moderate": {
                "approach": "Balanced Growth with Managed Risk",
                "rationale": """
                Your moderate profile seeks a **balanced approach** between growth and stability. 
                I've allocated 60% to equity funds for wealth creation potential, while 40% in debt/hybrid 
                funds provides cushioning during market volatility. This is ideal for medium-term goals.
                """,
                "key_points": [
                    "60-40 equity-debt split for optimal risk-adjusted returns",
                    "Mix of large-cap (stability) and multi-cap (growth) funds",
                    "Diversification across 8-10 funds to reduce single-fund risk",
                    "Suitable for 3-7 year investment horizons with moderate risk tolerance"
                ]
            },
            "Aggressive": {
                "approach": "Wealth Maximization through Growth Assets",
                "rationale": """
                Your aggressive profile prioritizes **maximum wealth creation** over short-term volatility. 
                I've allocated 80% to equity funds with emphasis on mid/multi-cap for higher growth potential, 
                while maintaining 20% in safer assets for portfolio balance.
                """,
                "key_points": [
                    "80% equity allocation targeting double-digit returns",
                    "Higher exposure to mid-cap and multi-cap for growth acceleration",
                    "Minimal debt allocation (only for rebalancing opportunities)",
                    "Best suited for 7+ year horizons with high risk tolerance"
                ]
            },
            "Growth Focused": {
                "approach": "Maximum Capital Appreciation Strategy",
                "rationale": """
                Your growth-focused profile seeks **exceptional returns** through high-growth segments. 
                I've allocated 90%+ to small/mid-cap equity funds which historically outperform but with 
                higher volatility. This requires strong conviction and long-term commitment.
                """,
                "key_points": [
                    "90%+ allocation to high-growth small and mid-cap segments",
                    "Focus on emerging companies with exponential growth potential",
                    "Expect 20-30% annual volatility in exchange for superior long-term returns",
                    "Only for experienced investors with 10+ year horizon"
                ]
            }
        }
        
        strategy = strategy_explanations.get(risk_profile, strategy_explanations["Moderate"])
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown(f"**Approach:** {strategy['approach']}")
            st.markdown(strategy['rationale'])
            
            st.markdown("**Key Strategic Decisions:**")
            for point in strategy['key_points']:
                st.markdown(f"• {point}")
        
        with col2:
            st.markdown("**Your Portfolio Mix:**")
            for category, percentage in sorted(category_breakdown.items(), key=lambda x: x[1], reverse=True):
                st.markdown(f"**{category}:** {percentage:.1f}%")
            
            st.markdown("---")
            total_funds = len(allocations)
            unique_amcs = len(set(a['amc'] for a in allocations))
            st.metric("Total Funds", total_funds)
            st.metric("AMCs", unique_amcs)
            st.caption("Well-diversified across multiple fund houses")
        
        st.markdown("---")
        
        # Display advisory note
        st.info(f"""
        **Allocation Philosophy:** Each fund is weighted based on a proprietary scoring system that evaluates:
        returns (40%), cost efficiency (20%), performance consistency (20%), plan type (10%), and category importance (10%).
        Higher quality funds receive larger allocations - this is **not** equal distribution.
        """)
        
        # Show detailed fund recommendations with reasoning
        st.markdown("### Fund-by-Fund Analysis")
        
        for i, fund in enumerate(allocations, 1):
            with st.expander(
                f"**{i}. {fund['scheme_name'][:60]}...** | "
                f"₹{fund['monthly_amount']:,.0f}/month ({fund['percentage']:.1f}%)",
                expanded=(i <= 3)
            ):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.markdown(f"**Category:** {fund['category']}")
                    st.markdown(f"**AMC:** {fund['amc']}")
                    st.markdown(f"**Current NAV:** ₹{fund['nav']:.2f}" if fund['nav'] else "**Current NAV:** N/A")
                    
                    # Show allocation reasoning
                    st.markdown("---")
                    st.markdown("**Why this allocation?**")
                    st.markdown(f"*{fund.get('allocation_reasoning', 'Strategic allocation based on risk profile')}*")
                    
                    # Show fund quality reasons
                    if fund.get('reasons'):
                        st.markdown("**✓ Fund Strengths:**")
                        for reason in fund['reasons'][:4]:  # Show top 4 reasons
                            st.markdown(f"  • {reason}")
                
                with col2:
                    st.metric("Quality Score", f"{fund.get('score', 0):.0f}/100")
                    st.metric("Monthly SIP", f"₹{fund['monthly_amount']:,.0f}")
                    st.metric("Allocation", f"{fund['percentage']:.1f}%")
                    st.metric("Expected Return", f"{fund['avg_return']:.1f}%")
                    st.metric("Expense Ratio", f"{fund['expense_ratio']:.2f}%")
        
        st.markdown("---")
        
        # Create allocation table
        st.markdown("### Portfolio Summary Table")
        df = pd.DataFrame(allocations)
        
        # Display as formatted table
        display_df = df[[
            'scheme_name', 'category', 'monthly_amount', 
            'percentage', 'avg_return', 'expense_ratio', 'score'
        ]].copy()
        
        display_df['monthly_amount'] = display_df['monthly_amount'].apply(lambda x: f"₹{x:,.0f}")
        display_df['percentage'] = display_df['percentage'].apply(lambda x: f"{x:.1f}%")
        display_df['avg_return'] = display_df['avg_return'].apply(lambda x: f"{x:.1f}%")
        display_df['expense_ratio'] = display_df['expense_ratio'].apply(lambda x: f"{x:.2f}%")
        display_df['score'] = display_df['score'].apply(lambda x: f"{x:.0f}/100")
        
        display_df.columns = [
            'Fund Name', 'Category', 'Monthly SIP', 
            'Weight %', 'Expected Return', 'Cost', 'Score'
        ]
        
        st.dataframe(display_df, hide_index=True, use_container_width=True)
        
        # Allocation chart
        st.markdown("### Allocation Breakdown")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Pie chart by category
            category_allocation = df.groupby('category')['percentage'].sum().reset_index()
            fig_category = px.pie(
                category_allocation,
                values='percentage',
                names='category',
                title='Allocation by Category',
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            fig_category.update_traces(textposition='inside', textinfo='percent+label')
            st.plotly_chart(fig_category, use_container_width=True)
        
        with col2:
            # Pie chart by AMC
            amc_allocation = df.groupby('amc')['percentage'].sum().reset_index()
            fig_amc = px.pie(
                amc_allocation,
                values='percentage',
                names='amc',
                title='Allocation by AMC',
                color_discrete_sequence=px.colors.qualitative.Pastel
            )
            fig_amc.update_traces(textposition='inside', textinfo='percent+label')
            st.plotly_chart(fig_amc, use_container_width=True)

with tab3:
    if 'allocations' in st.session_state:
        allocations = st.session_state.allocations
        monthly_investment = st.session_state.monthly_investment
        investment_horizon = st.session_state.investment_horizon
        
        # Calculate portfolio metrics
        metrics = calculate_portfolio_metrics(allocations, monthly_investment, investment_horizon)
        
        st.markdown("## Return Projections")
        
        # Display key metrics
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.markdown("### 🔒 Conservative Scenario")
            st.metric("Expected Return", f"{metrics['min_return']:.1f}% p.a.")
            st.metric("Future Value", f"₹{metrics['min_value']:,.0f}")
            st.metric("Total Gain", f"₹{metrics['min_gain']:,.0f}", 
                     delta=f"{(metrics['min_gain']/metrics['total_invested']*100):.1f}%")
        
        with col2:
            st.markdown("### Realistic Scenario")
            st.metric("Expected Return", f"{metrics['avg_return']:.1f}% p.a.")
            st.metric("Future Value", f"₹{metrics['avg_value']:,.0f}")
            st.metric("Total Gain", f"₹{metrics['avg_gain']:,.0f}",
                     delta=f"{(metrics['avg_gain']/metrics['total_invested']*100):.1f}%")
        
        with col3:
            st.markdown("### 🚀 Optimistic Scenario")
            st.metric("Expected Return", f"{metrics['max_return']:.1f}% p.a.")
            st.metric("Future Value", f"₹{metrics['max_value']:,.0f}")
            st.metric("Total Gain", f"₹{metrics['max_gain']:,.0f}",
                     delta=f"{(metrics['max_gain']/metrics['total_invested']*100):.1f}%")
        
        st.markdown("---")
        
        # Detailed breakdown
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### Investment Summary")
            st.metric("Monthly Investment", f"₹{monthly_investment:,}")
            st.metric("Investment Period", f"{investment_horizon} years ({investment_horizon*12} months)")
            st.metric("Total Amount Invested", f"₹{metrics['total_invested']:,.0f}")
            
        with col2:
            st.markdown("### Portfolio Returns")
            st.metric("Minimum Expected Gain", f"₹{metrics['min_gain']:,.0f}")
            st.metric("Realistic Expected Gain", f"₹{metrics['avg_gain']:,.0f}")
            st.metric("Maximum Potential Gain", f"₹{metrics['max_gain']:,.0f}")
        
        st.markdown("---")
        
        # Growth projection chart
        st.markdown("### Portfolio Growth Projection")
        
        # Calculate year-by-year values
        years_range = list(range(1, investment_horizon + 1))
        
        conservative_values = [
            calculate_sip_future_value(monthly_investment, metrics['min_return'], y) 
            for y in years_range
        ]
        realistic_values = [
            calculate_sip_future_value(monthly_investment, metrics['avg_return'], y) 
            for y in years_range
        ]
        optimistic_values = [
            calculate_sip_future_value(monthly_investment, metrics['max_return'], y) 
            for y in years_range
        ]
        invested_values = [monthly_investment * y * 12 for y in years_range]
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=years_range,
            y=invested_values,
            name='Total Invested',
            line=dict(color='gray', dash='dash')
        ))
        
        fig.add_trace(go.Scatter(
            x=years_range,
            y=conservative_values,
            name='Conservative',
            line=dict(color='orange')
        ))
        
        fig.add_trace(go.Scatter(
            x=years_range,
            y=realistic_values,
            name='Realistic',
            line=dict(color='blue', width=3)
        ))
        
        fig.add_trace(go.Scatter(
            x=years_range,
            y=optimistic_values,
            name='Optimistic',
            line=dict(color='green')
        ))
        
        fig.update_layout(
            title='Portfolio Value Over Time',
            xaxis_title='Years',
            yaxis_title='Portfolio Value (₹)',
            hovermode='x unified',
            height=500
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Year-wise breakdown table
        st.markdown("### 📅 Year-Wise Breakdown")
        
        breakdown_data = []
        for i, year in enumerate(years_range):
            breakdown_data.append({
                'Year': year,
                'Invested': f"₹{invested_values[i]:,.0f}",
                'Conservative': f"₹{conservative_values[i]:,.0f}",
                'Realistic': f"₹{realistic_values[i]:,.0f}",
                'Optimistic': f"₹{optimistic_values[i]:,.0f}"
            })
        
        breakdown_df = pd.DataFrame(breakdown_data)
        st.dataframe(breakdown_df, hide_index=True, use_container_width=True)
        
        st.markdown("---")
        
        # Important notes
        st.markdown("### Important Considerations")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("""
            **Assumptions & Disclaimers:**
            - Returns are based on historical performance
            - Past performance doesn't guarantee future returns
            - Market risks and volatility not accounted for
            - Assumes consistent monthly investment
            - No tax implications considered
            - Expense ratios may impact actual returns
            """)
        
        with col2:
            st.markdown("""
            **Recommendations:**
            - Review portfolio annually
            - Rebalance based on market conditions
            - Increase SIP with salary increments
            - Consider step-up SIP (10% annual increase)
            - Maintain emergency fund separately
            - Diversify across multiple fund houses
            """)
        
        # Download option
        st.markdown("---")
        if st.button("📥 Download Portfolio Report", use_container_width=True):
            # Create report
            report_df = pd.DataFrame(allocations)
            csv = report_df.to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name=f"portfolio_plan_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv"
            )
    
    else:
        st.info("Go to 'Fund Recommendations' tab and generate your portfolio first")

with tab4:
    st.markdown("## AI Financial Advisor Analysis")
    
    if agent is None or not FOUNDRY_AVAILABLE:
        st.warning("AI Financial Advisor requires Azure AI Foundry connection")
        st.info("""
        The AI advisor provides personalized financial planning insights including:
        - Corpus adequacy analysis
        - Inflation impact assessment  
        - Investment sufficiency review
        - Risk-return alignment
        - Actionable recommendations
        
        Please configure Azure AI Foundry to enable this feature.
        """)
    elif 'allocations' not in st.session_state:
        st.info("Generate your portfolio first in the 'Fund Recommendations' tab")
    else:
        # Calculate portfolio metrics for agent
        allocations = st.session_state.allocations
        monthly_investment = st.session_state.monthly_investment
        investment_horizon = st.session_state.investment_horizon
        corpus_required = st.session_state.corpus_required
        current_corpus_future_value = st.session_state.get('current_corpus_future_value', 0)
        current_corpus = st.session_state.get('current_corpus', 0)
        
        metrics = calculate_portfolio_metrics(allocations, monthly_investment, investment_horizon)
        
        # Calculate total wealth and corpus gap
        new_sip_value = metrics['avg_value']
        total_wealth = new_sip_value + current_corpus_future_value
        corpus_gap = total_wealth - corpus_required
        gap_percentage = (corpus_gap / corpus_required * 100) if corpus_required > 0 else 0
        
        # Display key metrics
        st.markdown("### Comprehensive Financial Gap Analysis")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "Current Corpus (Now)",
                f"₹{current_corpus:,.0f}",
                help="Your existing investments"
            )
            st.metric(
                "Current Corpus (Future)",
                f"₹{current_corpus_future_value:,.0f}",
                help=f"Projected value after {investment_horizon} years"
            )
        
        with col2:
            st.metric(
                "New SIP Portfolio Value",
                f"₹{new_sip_value:,.0f}",
                help="Value from monthly SIP investments"
            )
            st.metric(
                "Total Wealth at Horizon",
                f"₹{total_wealth:,.0f}",
                help="Current corpus + New SIP portfolio"
            )
        
        with col3:
            st.metric(
                "Corpus Required",
                f"₹{corpus_required:,.0f}",
                help="Amount needed for future expenses"
            )
            additional_needed = max(0, corpus_required - current_corpus_future_value)
            st.metric(
                "Additional Corpus Needed",
                f"₹{additional_needed:,.0f}",
                help="Beyond existing corpus projection"
            )
        
        with col4:
            st.metric(
                "Net Gap (Surplus/Shortfall)",
                f"₹{corpus_gap:,.0f}",
                delta=f"{gap_percentage:.1f}%",
                delta_color="normal" if corpus_gap >= 0 else "inverse"
            )
            # Calculate additional monthly investment needed to bridge the gap
            if corpus_gap < 0:
                monthly_increase_needed = abs(corpus_gap) / (investment_horizon * 12) / ((1 + metrics['avg_return']/100/12) ** (investment_horizon * 12 / 2))
                st.metric(
                    "Additional SIP Needed",
                    f"₹{monthly_increase_needed:,.0f}/month",
                    help="Increase monthly SIP by this amount to meet corpus requirement"
                )
            else:
                st.metric(
                    "No Additional SIP Needed",
                    "On Track",
                    help="Your current plan is sufficient"
                )
        
        # Highlight monthly investment requirement
        st.markdown("---")
        
        if corpus_gap < 0:
            monthly_increase_needed = abs(corpus_gap) / (investment_horizon * 12) / ((1 + metrics['avg_return']/100/12) ** (investment_horizon * 12 / 2))
            total_required_sip = monthly_investment + monthly_increase_needed
            
            st.markdown(f"""
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 1.5rem; border-radius: 12px; color: white; margin: 1rem 0;">
                <h3 style="margin-top: 0; color: white;">Monthly Investment Recommendation</h3>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-top: 1rem;">
                    <div>
                        <div style="font-size: 0.875rem; opacity: 0.9;">Current Monthly SIP</div>
                        <div style="font-size: 1.5rem; font-weight: 700;">₹{monthly_investment:,}</div>
                    </div>
                    <div>
                        <div style="font-size: 0.875rem; opacity: 0.9;">Additional SIP Required</div>
                        <div style="font-size: 1.5rem; font-weight: 700; color: #ffd700;">+ ₹{monthly_increase_needed:,.0f}</div>
                    </div>
                    <div>
                        <div style="font-size: 0.875rem; opacity: 0.9;">Total Recommended SIP</div>
                        <div style="font-size: 1.75rem; font-weight: 700; color: #90EE90;">₹{total_required_sip:,.0f}</div>
                    </div>
                </div>
                <p style="margin-top: 1rem; margin-bottom: 0; font-size: 0.875rem; opacity: 0.9;">
                    Increase your SIP by <strong>₹{monthly_increase_needed:,.0f}/month</strong> to achieve your financial goals!
                </p>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div style="background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); padding: 1.5rem; border-radius: 12px; color: white; margin: 1rem 0;">
                <h3 style="margin-top: 0; color: white;">Investment Status: On Track</h3>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-top: 1rem;">
                    <div>
                        <div style="font-size: 0.875rem; opacity: 0.9;">Current Monthly SIP</div>
                        <div style="font-size: 1.5rem; font-weight: 700;">₹{monthly_investment:,}</div>
                    </div>
                    <div>
                        <div style="font-size: 0.875rem; opacity: 0.9;">Surplus Expected</div>
                        <div style="font-size: 1.5rem; font-weight: 700;">₹{corpus_gap:,.0f}</div>
                    </div>
                    <div>
                        <div style="font-size: 0.875rem; opacity: 0.9;">Status</div>
                        <div style="font-size: 1.5rem; font-weight: 700;">Sufficient</div>
                    </div>
                </div>
                <p style="margin-top: 1rem; margin-bottom: 0; font-size: 0.875rem; opacity: 0.9;">
                    Your current SIP of <strong>₹{monthly_investment:,}/month</strong> is sufficient to meet your goals!
                </p>
            </div>
            """, unsafe_allow_html=True)
        
        # Show gap analysis
        if corpus_gap >= 0:
            st.success(f"""
            **Congratulations!** Your complete financial plan is on track to meet future expense requirements.
            
            **Wealth Breakdown:**
            - Existing Corpus (Projected): ₹{current_corpus_future_value:,.0f}
            - New SIP Portfolio: ₹{new_sip_value:,.0f}
            - **Total Wealth**: ₹{total_wealth:,.0f}
            - Against Requirement: ₹{corpus_required:,.0f}
            
            **Surplus:** ₹{corpus_gap:,.0f} ({gap_percentage:.1f}% above requirement)
            
            This provides a comfortable buffer for unexpected expenses, lifestyle upgrades, or early retirement planning.
            """)
        else:
            shortfall_percentage = abs(gap_percentage)
            monthly_increase_needed = abs(corpus_gap) / (investment_horizon * 12) / ((1 + metrics['avg_return']/100/12) ** (investment_horizon * 12 / 2))
            
            st.warning(f"""
            **Action Required!** Your investment plan falls short of the corpus requirement.
            
            **Wealth Breakdown:**
            - Existing Corpus (Projected): ₹{current_corpus_future_value:,.0f}
            - New SIP Portfolio: ₹{new_sip_value:,.0f}
            - **Total Wealth**: ₹{total_wealth:,.0f}
            - Against Requirement: ₹{corpus_required:,.0f}
            
            **Shortfall:** ₹{abs(corpus_gap):,.0f} ({shortfall_percentage:.1f}% below requirement)
            
            **Recommended Solutions:**
            1. **Increase Monthly SIP**: Add ₹{monthly_increase_needed:,.0f} to your current ₹{monthly_investment:,.0f} SIP
            2. **Extend Timeline**: Consider {int(abs(corpus_gap) / (monthly_investment * 12 * metrics['avg_return'] / 100) / 2)} more years
            3. **Optimize Existing Corpus**: Rebalance ₹{current_corpus:,.0f} for potentially higher returns
            4. **Step-up SIP**: Increase SIP by 10-15% annually
            5. **Review Expenses**: Reduce future lifestyle expectations or dependent liabilities
            """)
        
        st.markdown("---")
        
        # Get AI agent reasoning
        if st.button("Get AI Financial Advisor Analysis", type="primary", use_container_width=True):
            with st.spinner("AI Financial Advisor is analyzing your complete financial plan..."):
                
                # Prepare portfolio data for agent
                portfolio_data = {
                    'total_invested': metrics['total_invested'],
                    'expected_value': metrics['avg_value'],
                    'expected_return': metrics['avg_return'],
                    'num_funds': len(allocations),
                    'categories': ', '.join(set(a['category'] for a in allocations))
                }
                
                # Get agent reasoning
                reasoning = get_agent_financial_reasoning(
                    st.session_state.profile_data,
                    portfolio_data,
                    corpus_gap
                )
                
                if reasoning:
                    st.markdown("### AI Financial Advisor's Comprehensive Analysis")
                    
                    st.markdown(reasoning)
                    
                    # Save reasoning to session state
                    st.session_state.ai_reasoning = reasoning
                    
                    st.success("Analysis complete! Review the recommendations above.")
                else:
                    st.error("❌ Unable to get AI analysis. Please try again or check Foundry connection.")
        
        # Display previous reasoning if available
        if 'ai_reasoning' in st.session_state and st.session_state.ai_reasoning:
            with st.expander("View Previous AI Analysis", expanded=False):
                st.markdown(st.session_state.ai_reasoning)
        
        st.markdown("---")
        
        # Additional analysis sections
        st.markdown("### What-If Scenarios")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.markdown("**Scenario 1: Lower Returns (-2%)**")
            lower_new_sip = calculate_sip_future_value(monthly_investment, metrics['avg_return'] - 2, investment_horizon)
            # Assume current corpus also gets 2% lower return
            lower_corpus_return = st.session_state.get('expected_corpus_return', 10) - 2
            lower_current_corpus = current_corpus * ((1 + lower_corpus_return / 100) ** investment_horizon)
            lower_total = lower_new_sip + lower_current_corpus
            lower_gap = lower_total - corpus_required
            
            st.metric("New SIP Value", f"₹{lower_new_sip:,.0f}")
            st.metric("Total Wealth", f"₹{lower_total:,.0f}")
            st.metric("Gap", f"₹{lower_gap:,.0f}", delta_color="normal" if lower_gap >= 0 else "inverse")
            
            if lower_gap < 0:
                st.caption(f"Need ₹{abs(lower_gap)/investment_horizon/12:,.0f} more/month")
        
        with col2:
            st.markdown("**Scenario 2: Higher Expenses (+20%)**")
            higher_corpus_req = corpus_required * 1.2
            higher_gap = total_wealth - higher_corpus_req
            
            st.metric("Required Corpus", f"₹{higher_corpus_req:,.0f}")
            st.metric("Total Wealth", f"₹{total_wealth:,.0f}")
            st.metric("Gap", f"₹{higher_gap:,.0f}", delta_color="normal" if higher_gap >= 0 else "inverse")
            
            if higher_gap < 0:
                st.caption(f"Need ₹{abs(higher_gap)/investment_horizon/12:,.0f} more/month")
        
        with col3:
            st.markdown("**Scenario 3: Dependent Stays**")
            # What if dependent doesn't become independent?
            dependent_stays_factor = 1.0  # 100% expenses
            dependent_stays_corpus = corpus_required * (dependent_stays_factor / st.session_state.get('dependent_adjustment', 1.0))
            dependent_stays_gap = total_wealth - dependent_stays_corpus
            
            st.metric("Required Corpus", f"₹{dependent_stays_corpus:,.0f}")
            st.metric("Total Wealth", f"₹{total_wealth:,.0f}")
            st.metric("Gap", f"₹{dependent_stays_gap:,.0f}", delta_color="normal" if dependent_stays_gap >= 0 else "inverse")
            
            if dependent_stays_gap < 0:
                st.caption(f"Need ₹{abs(dependent_stays_gap)/investment_horizon/12:,.0f} more/month")
