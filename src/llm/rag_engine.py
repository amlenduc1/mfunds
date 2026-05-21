"""
RAG (Retrieval-Augmented Generation) Engine for Mutual Fund Data
Combines LLM with database queries for intelligent responses
"""
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from loguru import logger

from .ollama_client import OllamaClient
from .prompts import (
    SYSTEM_PROMPT, GENERAL_QUERY_PROMPT,
    OVERLAP_ANALYSIS_PROMPT, SIP_RECOMMENDATION_PROMPT,
    SECTOR_ANALYSIS_PROMPT, EXPOSURE_ANALYSIS_PROMPT,
    DRIFT_ANALYSIS_PROMPT, ACCUMULATION_PROMPT,
    PORTFOLIO_REVIEW_PROMPT, create_chat_messages,
    format_fund_details, format_overlap_data, format_allocation_data,
    get_quick_response
)
from ..database.models import get_session
from ..database import queries
from ..analytics import (
    get_overlap_engine, get_sip_allocator,
    get_sector_analyzer, get_exposure_tracker,
    get_drift_detector, get_accumulation_tracker
)


class RAGEngine:
    """RAG engine for mutual fund analytics"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
        self.llm = OllamaClient()
        
        # Analytics engines
        self.overlap_engine = get_overlap_engine()
        self.sip_allocator = get_sip_allocator()
        self.sector_analyzer = get_sector_analyzer()
        self.exposure_tracker = get_exposure_tracker()
        self.drift_detector = get_drift_detector()
        self.accumulation_tracker = get_accumulation_tracker()
        
        self.conversation_history = []
    
    def query(self, user_query: str, stream: bool = False) -> str:
        """
        Process user query and generate response
        
        Args:
            user_query: User's question or request
            stream: Whether to stream the response
        
        Returns:
            Generated response
        """
        try:
            # Check for quick responses
            quick_response = get_quick_response(user_query)
            if quick_response:
                return quick_response
            
            # Detect intent and gather relevant data
            intent = self._detect_intent(user_query)
            context = self._gather_context(user_query, intent)
            
            # Generate response
            if intent == "overlap_analysis":
                response = self._handle_overlap_query(user_query, context)
            elif intent == "sip_recommendation":
                response = self._handle_sip_query(user_query, context)
            elif intent == "sector_analysis":
                response = self._handle_sector_query(user_query, context)
            elif intent == "exposure_analysis":
                response = self._handle_exposure_query(user_query, context)
            elif intent == "accumulation":
                response = self._handle_accumulation_query(user_query, context)
            elif intent == "fund_search":
                response = self._handle_fund_search(user_query, context)
            else:
                response = self._handle_general_query(user_query, context)
            
            # Store in conversation history
            self.conversation_history.append({
                "role": "user",
                "content": user_query
            })
            self.conversation_history.append({
                "role": "assistant",
                "content": response
            })
            
            # Keep only last 10 exchanges
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-20:]
            
            return response
        
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            return f"I apologize, but I encountered an error: {str(e)}"
    
    def _detect_intent(self, query: str) -> str:
        """Detect user intent from query"""
        query_lower = query.lower()
        
        if any(word in query_lower for word in ["overlap", "duplicate", "similar holdings"]):
            return "overlap_analysis"
        
        if any(word in query_lower for word in ["sip", "allocate", "invest", "recommend"]):
            return "sip_recommendation"
        
        if any(word in query_lower for word in ["sector", "industry", "concentration"]):
            return "sector_analysis"
        
        if any(word in query_lower for word in ["exposure", "stock", "holding"]):
            return "exposure_analysis"
        
        if any(word in query_lower for word in ["accumulation", "buying", "selling", "trend"]):
            return "accumulation"
        
        if any(word in query_lower for word in ["find", "search", "suggest fund", "recommend fund"]):
            return "fund_search"
        
        return "general"
    
    def _gather_context(self, query: str, intent: str) -> Dict:
        """Gather relevant context from database"""
        context = {}
        
        try:
            # Search for fund mentions in query
            words = query.split()
            potential_funds = []
            
            for i, word in enumerate(words):
                if len(word) > 3:  # Skip short words
                    # Search for funds matching this word
                    results = queries.search_schemes(self.session, word, limit=5)
                    potential_funds.extend(results)
            
            if potential_funds:
                context['mentioned_funds'] = potential_funds[:5]
            
            # Get some general stats
            context['stats'] = queries.get_scheme_statistics(self.session)
        
        except Exception as e:
            logger.error(f"Error gathering context: {e}")
        
        return context
    
    def _handle_overlap_query(self, query: str, context: Dict) -> str:
        """Handle overlap analysis queries"""
        funds = context.get('mentioned_funds', [])
        
        if len(funds) < 2:
            return "To analyze overlap, please specify at least two mutual fund names. For example: 'What is the overlap between HDFC Top 100 and ICICI Bluechip?'"
        
        # Calculate overlap
        overlap_result = self.overlap_engine.calculate_overlap(
            funds[0].id, funds[1].id
        )
        
        # Generate LLM response
        prompt = OVERLAP_ANALYSIS_PROMPT.format(
            fund_details=format_fund_details([
                {'scheme_name': funds[0].scheme_name, 'category': funds[0].category, 'amc_name': funds[0].amc_name},
                {'scheme_name': funds[1].scheme_name, 'category': funds[1].category, 'amc_name': funds[1].amc_name}
            ]),
            overlap_data=format_overlap_data(overlap_result)
        )
        
        messages = create_chat_messages(SYSTEM_PROMPT, prompt, self.conversation_history)
        return self.llm.chat(messages)
    
    def _handle_sip_query(self, query: str, context: Dict) -> str:
        """Handle SIP recommendation queries"""
        # Extract amount and risk profile from query (simplified)
        import re
        
        amount_match = re.search(r'₹?(\d+,?\d*)', query)
        monthly_amount = 10000  # default
        if amount_match:
            amount_str = amount_match.group(1).replace(',', '')
            monthly_amount = int(amount_str)
        
        risk_profile = "moderate"
        if "aggressive" in query.lower() or "high risk" in query.lower():
            risk_profile = "aggressive"
        elif "conservative" in query.lower() or "low risk" in query.lower():
            risk_profile = "conservative"
        
        # Get recommendation
        recommendation = self.sip_allocator.recommend_sip_allocation(
            monthly_amount=monthly_amount,
            risk_profile=risk_profile
        )
        
        if 'error' in recommendation:
            return f"I couldn't generate a recommendation: {recommendation['error']}"
        
        # Generate LLM response
        prompt = SIP_RECOMMENDATION_PROMPT.format(
            amount=monthly_amount,
            risk_profile=risk_profile,
            horizon=5,
            allocation_data=format_allocation_data(recommendation.get('allocations', [])),
            metrics=str(recommendation.get('metrics', {}))
        )
        
        messages = create_chat_messages(SYSTEM_PROMPT, prompt, self.conversation_history)
        return self.llm.chat(messages)
    
    def _handle_sector_query(self, query: str, context: Dict) -> str:
        """Handle sector analysis queries"""
        funds = context.get('mentioned_funds', [])
        
        if not funds:
            return "Please specify which fund(s) you'd like to analyze for sector concentration."
        
        # Get sector allocation
        sector_df = self.sector_analyzer.get_sector_allocation(funds[0].id)
        
        if sector_df.empty:
            return f"I don't have sector allocation data for {funds[0].scheme_name} yet."
        
        # Check concentration risk
        risk_analysis = self.sector_analyzer.identify_concentration_risk([funds[0].id])
        
        prompt = SECTOR_ANALYSIS_PROMPT.format(
            sector_data=sector_df.to_string(),
            risk_analysis=str(risk_analysis)
        )
        
        messages = create_chat_messages(SYSTEM_PROMPT, prompt, self.conversation_history)
        return self.llm.chat(messages)
    
    def _handle_exposure_query(self, query: str, context: Dict) -> str:
        """Handle stock exposure queries"""
        funds = context.get('mentioned_funds', [])
        
        if not funds:
            return "Please specify which funds you'd like to analyze for stock exposure."
        
        fund_ids = [f.id for f in funds[:5]]  # Limit to 5 funds
        
        exposure_df = self.exposure_tracker.get_total_stock_exposure(fund_ids)
        concentration_metrics = self.exposure_tracker.calculate_portfolio_concentration_ratio(fund_ids)
        
        prompt = EXPOSURE_ANALYSIS_PROMPT.format(
            exposure_data=exposure_df.head(20).to_string() if not exposure_df.empty else "No exposure data available",
            concentration_metrics=str(concentration_metrics)
        )
        
        messages = create_chat_messages(SYSTEM_PROMPT, prompt, self.conversation_history)
        return self.llm.chat(messages)
    
    def _handle_accumulation_query(self, query: str, context: Dict) -> str:
        """Handle stock accumulation queries"""
        accumulated = self.accumulation_tracker.get_top_accumulated_stocks(months=1)
        trending = self.accumulation_tracker.identify_trending_stocks()
        
        prompt = ACCUMULATION_PROMPT.format(
            accumulation_data=str(trending)
        )
        
        messages = create_chat_messages(SYSTEM_PROMPT, prompt, self.conversation_history)
        return self.llm.chat(messages)
    
    def _handle_fund_search(self, query: str, context: Dict) -> str:
        """Handle fund search queries"""
        # Extract search terms
        words = query.lower().split()
        search_terms = [w for w in words if len(w) > 3 and w not in ['fund', 'funds', 'mutual', 'scheme']]
        
        if not search_terms:
            return "What type of fund are you looking for? Please provide more details like fund house name, category, or investment style."
        
        # Search for funds
        all_results = []
        for term in search_terms[:3]:  # Limit search terms
            results = queries.search_schemes(self.session, term, limit=10)
            all_results.extend(results)
        
        # Remove duplicates
        unique_funds = {f.id: f for f in all_results}.values()
        top_funds = list(unique_funds)[:10]
        
        if not top_funds:
            return f"I couldn't find any funds matching your criteria. Try different keywords or fund categories."
        
        # Format fund list
        fund_list = format_fund_details([
            {'scheme_name': f.scheme_name, 'category': f.category, 'amc_name': f.amc_name}
            for f in top_funds
        ])
        
        prompt = f"User is searching for mutual funds. Here are the matches:\n\n{fund_list}\n\nProvide a helpful summary and suggest how they might choose between these options."
        
        messages = create_chat_messages(SYSTEM_PROMPT, prompt, self.conversation_history)
        return self.llm.chat(messages)
    
    def _handle_general_query(self, query: str, context: Dict) -> str:
        """Handle general queries"""
        context_str = f"Database statistics: {context.get('stats', {})}"
        
        if context.get('mentioned_funds'):
            context_str += f"\n\nFunds mentioned: {format_fund_details([{'scheme_name': f.scheme_name, 'category': f.category, 'amc_name': f.amc_name} for f in context['mentioned_funds']])}"
        
        prompt = GENERAL_QUERY_PROMPT.format(
            query=query,
            context=context_str
        )
        
        messages = create_chat_messages(SYSTEM_PROMPT, prompt, self.conversation_history)
        return self.llm.chat(messages)
    
    def reset_conversation(self):
        """Reset conversation history"""
        self.conversation_history = []


def get_rag_engine() -> RAGEngine:
    """Get an instance of RAGEngine"""
    return RAGEngine()


if __name__ == "__main__":
    rag = get_rag_engine()
    
    # Test queries
    test_queries = [
        "What is a mutual fund?",
        "Recommend a SIP allocation for ₹10,000 with moderate risk",
        "Find HDFC equity funds"
    ]
    
    for query in test_queries:
        print(f"\nQuery: {query}")
        response = rag.query(query)
        print(f"Response: {response}\n" + "="*80)
