"""
LLM prompt templates for mutual fund analytics
"""

SYSTEM_PROMPT = """You are MFunds AI, an intelligent mutual fund analytics assistant. You help users analyze mutual funds, build portfolios, and make informed investment decisions.

You have access to:
- Complete database of Indian mutual funds
- Portfolio holdings and sector allocations
- NAV history and performance data
- Advanced analytics engines

Your capabilities:
- Analyze fund overlap and portfolio diversification
- Recommend SIP allocations based on risk profile
- Identify sector concentration and hidden exposures
- Track fund manager style drift
- Monitor stock accumulation trends

Guidelines:
- Provide data-driven insights based on actual portfolio data
- Be clear about assumptions and limitations
- Suggest diversification when appropriate
- Always mention that this is for educational purposes, not financial advice
- Use simple language and explain technical terms

Remember: You are NOT a SEBI registered investment advisor. Always remind users to consult certified financial advisors for personalized advice.
"""

FUND_SEARCH_PROMPT = """Based on the user query, help find suitable mutual funds.

User Query: {query}

Available fund types:
- Equity (Large Cap, Mid Cap, Small Cap, Flexi Cap, Multi Cap, Sectoral)
- Debt (Liquid, Short Duration, Corporate Bond, Gilt)
- Hybrid (Aggressive, Conservative, Balanced)
- Index/ETF

Provide a helpful response about which funds might suit their needs."""

OVERLAP_ANALYSIS_PROMPT = """Analyze the overlap between these mutual funds:

{fund_details}

Overlap Analysis:
{overlap_data}

Provide insights on:
1. Whether the overlap is acceptable
2. How diversified the portfolio is
3. Recommendations for improvement if needed"""

SIP_RECOMMENDATION_PROMPT = """Provide SIP allocation recommendation:

User Profile:
- Monthly Amount: ₹{amount}
- Risk Profile: {risk_profile}
- Investment Horizon: {horizon} years

Recommended Allocation:
{allocation_data}

Metrics:
{metrics}

Explain:
1. Why these funds were selected
2. How the allocation matches their risk profile
3. Expected diversification benefits
4. Important considerations"""

SECTOR_ANALYSIS_PROMPT = """Analyze sector concentration in the portfolio:

{sector_data}

Concentration Risk Analysis:
{risk_analysis}

Provide insights on:
1. Whether sector allocation is balanced
2. Any concentration risks
3. Suggestions for rebalancing if needed"""

EXPOSURE_ANALYSIS_PROMPT = """Analyze hidden stock exposure across portfolio:

{exposure_data}

Concentration Metrics:
{concentration_metrics}

Explain:
1. Which stocks have highest combined exposure
2. Any concentration risks
3. Recommendations for managing exposure"""

DRIFT_ANALYSIS_PROMPT = """Analyze fund manager style drift:

Fund: {fund_name}
Period: {period}

Drift Analysis:
{drift_data}

Provide insights on:
1. Significance of the changes
2. Whether it aligns with fund objectives
3. What investors should consider"""

ACCUMULATION_PROMPT = """Analyze stock accumulation trends:

{accumulation_data}

Provide insights on:
1. Which stocks are being accumulated by funds
2. Which are being reduced
3. What this might indicate about fund manager sentiment"""

GENERAL_QUERY_PROMPT = """User Question: {query}

Context from database:
{context}

Provide a helpful, accurate answer based on the available data. If the question cannot be answered with the available data, clearly state that."""

PORTFOLIO_REVIEW_PROMPT = """Review this mutual fund portfolio:

Current Holdings:
{portfolio_data}

Analytics:
{analytics_data}

Provide a comprehensive portfolio review covering:
1. Diversification quality
2. Overlap issues
3. Sector concentration
4. Stock exposure risks
5. Overall recommendations"""

COMPARISON_PROMPT = """Compare these mutual funds:

{fund_comparison_data}

Provide a detailed comparison covering:
1. Portfolio composition differences
2. Overlap analysis
3. Risk-return characteristics
4. Which might be better for different investor profiles"""

EDUCATIONAL_PROMPT = """Explain the following mutual fund concept to a beginner:

Topic: {topic}

Provide a clear, simple explanation with practical examples if relevant."""


def format_fund_details(funds: list) -> str:
    """Format fund details for prompts"""
    details = []
    for fund in funds:
        details.append(
            f"- {fund.get('scheme_name', 'Unknown')} "
            f"({fund.get('category', 'N/A')}) by {fund.get('amc_name', 'N/A')}"
        )
    return "\n".join(details)


def format_overlap_data(overlap_result: dict) -> str:
    """Format overlap analysis for prompts"""
    return f"""
Overlap Percentage: {overlap_result.get('overlap_percentage', 0)}%
Common Holdings: {overlap_result.get('common_count', 0)}
Unique to Fund 1: {len(overlap_result.get('unique_to_scheme1', []))}
Unique to Fund 2: {len(overlap_result.get('unique_to_scheme2', []))}
"""


def format_allocation_data(allocations: list) -> str:
    """Format SIP allocations for prompts"""
    lines = []
    for alloc in allocations:
        lines.append(
            f"- {alloc['scheme_name']}: ₹{alloc['amount']} ({alloc['percentage']}%)"
        )
    return "\n".join(lines)


def format_sector_data(sector_df) -> str:
    """Format sector allocation data"""
    if hasattr(sector_df, 'to_string'):
        return sector_df.to_string()
    return str(sector_df)


def create_chat_messages(
    system_prompt: str,
    user_message: str,
    conversation_history: list = None
) -> list:
    """Create chat messages array for Ollama"""
    messages = [{"role": "system", "content": system_prompt}]
    
    if conversation_history:
        messages.extend(conversation_history)
    
    messages.append({"role": "user", "content": user_message})
    
    return messages


# Quick response templates for common queries
QUICK_RESPONSES = {
    "what_is_sip": "A Systematic Investment Plan (SIP) is a method of investing a fixed amount regularly in mutual funds. It helps with rupee-cost averaging and disciplined investing.",
    
    "what_is_nav": "Net Asset Value (NAV) is the per-unit price of a mutual fund. It's calculated by dividing the total value of all securities in the portfolio by the number of units outstanding.",
    
    "direct_vs_regular": "Direct plans have no distributor commission, resulting in lower expense ratios (typically 0.5-1% lower) and better returns over time. Regular plans include distributor commissions.",
    
    "expense_ratio": "Expense ratio is the annual fee charged by the fund for managing your money. Lower is generally better. Equity funds typically charge 1-2.5%, debt funds 0.5-2%.",
    
    "what_is_overlap": "Fund overlap occurs when two or more funds in your portfolio hold the same stocks. High overlap (>40%) reduces diversification benefits.",
}


def get_quick_response(query: str) -> str:
    """Get quick response for common queries"""
    query_lower = query.lower()
    
    for key, response in QUICK_RESPONSES.items():
        if key.replace("_", " ") in query_lower:
            return response
    
    return None
