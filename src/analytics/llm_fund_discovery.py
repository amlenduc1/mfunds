"""
LLM-Powered Fund Discovery Engine
Handles natural language queries for fund recommendations
"""
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from loguru import logger
import json
import re
import requests

from ..database.models import get_session, MutualFundScheme
from ..database import queries
import config


class LLMFundDiscovery:
    """Natural language fund discovery using LLM reasoning"""
    
    def __init__(self, session: Session = None):
        self.session = session or get_session()
        self.llm = None  # Lazy loaded to avoid circular imports
    
    def _get_llm_client(self):
        """Lazy load LLM client to avoid circular imports"""
        if self.llm is None:
            from ..llm.ollama_client import OllamaClient
            self.llm = OllamaClient()
        return self.llm
    
    def discover_funds(
        self,
        user_query: str,
        limit: Optional[int] = None
    ) -> Dict:
        """
        Discover funds based on natural language query
        
        Args:
            user_query: Natural language query (e.g., "top 5 small cap funds")
            limit: Maximum funds to return (extracted from query if not provided)
        
        Returns:
            Dict with discovered funds and LLM reasoning
        """
        try:
            logger.info(f"Fund discovery query: {user_query}")
            
            # Step 1: Parse intent and extract filters
            intent = self._parse_query_intent(user_query)
            logger.info(f"Parsed intent: {intent}")
            
            # Step 2: Get candidate funds based on filters
            candidates = self._get_candidate_funds(intent)
            
            if not candidates:
                return {
                    'error': 'No funds found matching your criteria. Try different keywords or ensure fund data is available.',
                    'query': user_query,
                    'funds': []
                }
            
            logger.info(f"Found {len(candidates)} candidate funds")
            
            # Step 3: Prepare fund data for LLM (limit to reduce timeout)
            fund_summaries = self._prepare_fund_summaries(candidates[:6])  # Reduced to 6 for phi3 speed
            
            # Step 4: Get LLM recommendations
            limit = limit or intent.get('limit', 10)
            llm_response = self._get_llm_recommendations(
                user_query=user_query,
                fund_summaries=fund_summaries,
                intent=intent,
                limit=limit
            )
            
            if not llm_response or 'error' in llm_response:
                # Fallback: Return rule-based ranking
                logger.warning("LLM analysis failed, using rule-based ranking")
                return self._fallback_ranking(candidates, user_query, limit)
            
            # Step 5: Validate and format results
            final_results = self._format_results(
                llm_response=llm_response,
                candidates=candidates,
                user_query=user_query
            )
            
            return final_results
        
        except Exception as e:
            logger.error(f"Error in fund discovery: {e}")
            return {'error': str(e), 'query': user_query, 'funds': []}
    
    def _parse_query_intent(self, query: str) -> Dict:
        """Parse user query to extract intent and filters"""
        query_lower = query.lower()
        intent = {
            'original_query': query,
            'categories': [],
            'scheme_types': [],
            'limit': 10,
            'sort_by': 'best',  # best, returns, aum, expense
            'context': None
        }
        
        # Extract number (top N)
        numbers = re.findall(r'\b(\d+)\b', query)
        if numbers:
            intent['limit'] = min(int(numbers[0]), 20)  # Cap at 20
        
        # Detect categories
        category_keywords = {
            'large cap': ['large cap', 'largecap', 'blue chip', 'bluechip'],
            'mid cap': ['mid cap', 'midcap', 'mid-cap'],
            'small cap': ['small cap', 'smallcap', 'small-cap'],
            'multi cap': ['multi cap', 'multicap', 'multi-cap', 'diversified'],
            'flexi cap': ['flexi cap', 'flexicap', 'flexi-cap'],
            'sectoral': ['sectoral', 'sector', 'thematic'],
            'debt': ['debt', 'bond', 'fixed income'],
            'liquid': ['liquid', 'cash', 'money market'],
            'hybrid': ['hybrid', 'balanced', 'conservative']
        }
        
        for category, keywords in category_keywords.items():
            if any(kw in query_lower for kw in keywords):
                intent['categories'].append(category)
        
        # Detect scheme types
        if any(word in query_lower for word in ['equity', 'stock', 'shares']):
            intent['scheme_types'].append('Equity')
        if any(word in query_lower for word in ['debt', 'bond', 'fixed income']):
            intent['scheme_types'].append('Debt')
        if any(word in query_lower for word in ['hybrid', 'balanced']):
            intent['scheme_types'].append('Hybrid')
        
        # Detect context questions
        context_keywords = [
            'current scenario', 'market condition', 'right now', 'today',
            'best time', 'should i invest', 'which is better', 'compare'
        ]
        if any(kw in query_lower for kw in context_keywords):
            intent['context'] = 'market_analysis'
        
        # Detect sort preferences
        if any(word in query_lower for word in ['high return', 'best return', 'highest return']):
            intent['sort_by'] = 'returns'
        elif any(word in query_lower for word in ['low expense', 'cheap', 'lowest cost']):
            intent['sort_by'] = 'expense'
        elif any(word in query_lower for word in ['largest', 'biggest aum']):
            intent['sort_by'] = 'aum'
        
        return intent
    
    def _get_candidate_funds(self, intent: Dict) -> List[MutualFundScheme]:
        """Get candidate funds based on parsed intent"""
        query = self.session.query(MutualFundScheme).filter(
            MutualFundScheme.is_active == True
        )
        
        # Filter by scheme type
        if intent['scheme_types']:
            query = query.filter(MutualFundScheme.scheme_type.in_(intent['scheme_types']))
        
        # Filter by category (case-insensitive LIKE)
        if intent['categories']:
            category_filters = []
            for cat in intent['categories']:
                category_filters.append(MutualFundScheme.category.ilike(f'%{cat}%'))
            
            from sqlalchemy import or_
            query = query.filter(or_(*category_filters))
        
        # Prefer direct plans
        try:
            if hasattr(MutualFundScheme, 'is_direct'):
                direct_query = query.filter(MutualFundScheme.is_direct == True)
                direct_results = direct_query.all()
                if direct_results:
                    return direct_results
        except:
            pass
        
        results = query.all()
        
        # Filter to only include funds with holdings data
        filtered_results = []
        for fund in results[:100]:  # Limit to 100 for performance
            holdings = queries.get_latest_holdings(self.session, fund.id)
            if holdings:
                filtered_results.append(fund)
        
        return filtered_results
    
    def _prepare_fund_summaries(self, funds: List[MutualFundScheme]) -> List[Dict]:
        """Prepare structured fund data for LLM analysis"""
        summaries = []
        
        for fund in funds:
            holdings = queries.get_latest_holdings(self.session, fund.id)
            
            # Calculate portfolio metrics
            total_holdings = len(holdings) if holdings else 0
            top_10_concentration = sum(h.weightage for h in holdings[:10]) if holdings else 0
            
            # Get sector allocation
            sectors = {}
            if holdings:
                for h in holdings:
                    if h.sector:
                        sectors[h.sector] = sectors.get(h.sector, 0) + h.weightage
            
            # Simplified summary to reduce data size and prevent timeout
            summary = {
                'scheme_code': fund.scheme_code,
                'scheme_name': fund.scheme_name,
                'amc_name': fund.amc_name,
                'scheme_type': fund.scheme_type,
                'category': fund.category,
                'aum_crores': round(fund.aum, 0) if fund.aum else "Unknown",
                'expense_ratio': round(fund.expense_ratio, 2) if fund.expense_ratio else "Unknown",
                'holdings_count': total_holdings,
                'top_10_concentration': round(top_10_concentration, 1) if holdings else 0,
                'top_3_sectors': dict(sorted(sectors.items(), key=lambda x: x[1], reverse=True)[:3]),
                'top_3_holdings': [
                    {'name': h.security_name, 'weight': round(h.weightage, 1)}
                    for h in holdings[:3]
                ] if holdings else []
            }
            summaries.append(summary)
        
        return summaries
    
    def _get_llm_recommendations(
        self,
        user_query: str,
        fund_summaries: List[Dict],
        intent: Dict,
        limit: int
    ) -> Dict:
        """Use LLM to analyze funds and provide recommendations"""
        
        # Quick connectivity check
        try:
            from ..llm.ollama_client import OllamaClient
            llm_client = OllamaClient()
            test_response = llm_client.session.get(
                f"{llm_client.base_url}/api/tags",
                timeout=5
            )
            if test_response.status_code != 200:
                logger.warning("Ollama not responding, using fallback")
                return {'error': 'Ollama service not available'}
        except Exception as e:
            logger.warning(f"Cannot connect to Ollama: {e}")
            return {'error': f'Cannot connect to Ollama: {str(e)}'}
        
        # Build context-aware prompt
        context_guidance = ""
        if intent.get('context') == 'market_analysis':
            context_guidance = """
**Market Context Analysis Required:**
The user is asking about current market conditions or comparing fund types.
Please provide:
1. General market perspective for Indian equity/debt markets
2. Comparison of different fund types (if asked)
3. Suitability based on current economic scenario
4. Risk considerations
"""
        
        category_context = ""
        if intent.get('categories'):
            category_context = f"\n**Focus Categories:** {', '.join(intent['categories'])}"
        
        prompt = f"""You are an expert financial advisor specializing in Indian mutual funds. Analyze the following funds and recommend the best ones based on the user's query.

**User Query:** "{user_query}"
{category_context}
{context_guidance}

**Available Funds:**
{json.dumps(fund_summaries, indent=2)}

**Your Task:**
1. Understand what the user is asking for
2. Analyze each fund's characteristics:
   - Portfolio quality (diversification, concentration risk)
   - Fund size (AUM indicates stability)
   - Cost efficiency (expense ratio)
   - Sector allocation
   - Top holdings
3. Rank funds based on suitability for the query
4. Select the top {limit} funds
5. Provide detailed reasoning for each recommendation

**Output Format (JSON):**
{{
  "query_understanding": "Brief interpretation of what user is asking...",
  "market_context": "If user asked about current scenario, provide market perspective...",
  "recommended_funds": [
    {{
      "rank": 1,
      "scheme_code": "118989",
      "scheme_name": "Fund name",
      "score": 95,
      "strengths": [
        "Specific strength 1",
        "Specific strength 2"
      ],
      "considerations": [
        "Any concern or consideration"
      ],
      "best_for": "Type of investor this suits"
    }}
  ],
  "comparison_notes": "If comparing fund types, explain differences...",
  "overall_recommendation": "Summary advice based on query...",
  "risk_warning": "Any important risks to be aware of..."
}}

**Important Guidelines:**
- Prefer funds with lower expense ratios (< 1% is good, < 0.5% is excellent)
- Larger AUM (> 1000 crores) indicates stability and liquidity
- Top 10 concentration < 50% indicates good diversification
- Consider sector balance for equity funds
- For "current scenario" questions, provide balanced market perspective
- Be honest about data limitations (e.g., AUM unknown)
- Rank exactly {limit} funds, no more, no less

Provide ONLY the JSON response, no additional text."""

        try:
            logger.info("Sending fund discovery request to LLM...")
            logger.info(f"Analyzing {len(fund_summaries)} funds (reduced for phi3 speed)...")
            llm_client = self._get_llm_client()
            
            # Use custom longer timeout for fund discovery (5 minutes)
            response = llm_client.session.post(
                f"{llm_client.base_url}/api/generate",
                json={
                    "model": llm_client.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.4,
                        "num_predict": 1500  # Reduced for phi3 speed
                    }
                },
                timeout=300  # 5 minutes for complex analysis
            )
            
            if response.status_code != 200:
                logger.error(f"LLM returned status {response.status_code}")
                return {'error': f'LLM request failed with status {response.status_code}'}
            
            result = response.json()
            llm_text = result.get('response', '')
            
            if not llm_text:
                logger.error("Empty LLM response")
                return {'error': 'LLM did not provide recommendations'}
            
            # Extract JSON if wrapped in markdown code blocks
            llm_text = llm_text.strip()
            if '```json' in llm_text:
                llm_text = llm_text.split('```json')[1].split('```')[0].strip()
            elif '```' in llm_text:
                llm_text = llm_text.split('```')[1].split('```')[0].strip()
            
            recommendations = json.loads(llm_text)
            
            logger.info(f"LLM recommended {len(recommendations.get('recommended_funds', []))} funds")
            return recommendations
        
        except requests.exceptions.Timeout as e:
            logger.error(f"LLM request timed out after 300s: {e}")
            return {'error': 'LLM request timed out. Try with fewer funds or simpler query.'}
        
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.error(f"LLM response: {response.get('response', '')[:500]}")
            return {'error': 'Failed to parse LLM recommendations'}
        except Exception as e:
            logger.error(f"Error getting LLM recommendations: {e}")
            return {'error': str(e)}
    
    def _format_results(
        self,
        llm_response: Dict,
        candidates: List[MutualFundScheme],
        user_query: str
    ) -> Dict:
        """Format LLM response into final result structure"""
        
        recommended_funds = llm_response.get('recommended_funds', [])
        
        if not recommended_funds:
            return {
                'error': 'No funds recommended by LLM',
                'query': user_query,
                'funds': []
            }
        
        # Map scheme codes to fund objects
        scheme_map = {f.scheme_code: f for f in candidates}
        
        formatted_funds = []
        for rec in recommended_funds:
            scheme_code = rec.get('scheme_code')
            
            if scheme_code not in scheme_map:
                logger.warning(f"LLM recommended unknown scheme: {scheme_code}")
                continue
            
            fund = scheme_map[scheme_code]
            
            formatted_funds.append({
                'rank': rec.get('rank', 0),
                'scheme_id': fund.id,
                'scheme_code': fund.scheme_code,
                'scheme_name': fund.scheme_name,
                'amc_name': fund.amc_name,
                'scheme_type': fund.scheme_type,
                'category': fund.category,
                'aum': fund.aum,
                'expense_ratio': fund.expense_ratio,
                'score': rec.get('score', 0),
                'strengths': rec.get('strengths', []),
                'considerations': rec.get('considerations', []),
                'best_for': rec.get('best_for', '')
            })
        
        # Sort by rank
        formatted_funds.sort(key=lambda x: x['rank'])
        
        return {
            'query': user_query,
            'query_understanding': llm_response.get('query_understanding', ''),
            'market_context': llm_response.get('market_context'),
            'funds': formatted_funds,
            'comparison_notes': llm_response.get('comparison_notes'),
            'overall_recommendation': llm_response.get('overall_recommendation', ''),
            'risk_warning': llm_response.get('risk_warning'),
            'total_candidates_analyzed': len(candidates),
            'source': 'llm_discovery'
        }
    
    def _fallback_ranking(
        self,
        candidates: List[MutualFundScheme],
        user_query: str,
        limit: int
    ) -> Dict:
        """Fallback to rule-based ranking if LLM fails"""
        logger.info("Using rule-based fallback ranking")
        
        # Simple scoring based on available data
        scored_funds = []
        
        for fund in candidates[:50]:
            score = 50  # Base score
            
            holdings = queries.get_latest_holdings(self.session, fund.id)
            if holdings:
                score += 20
                
                # Diversification bonus
                if len(holdings) > 50:
                    score += 15
                elif len(holdings) > 30:
                    score += 10
                
                # Concentration penalty
                top_10 = sum(h.weightage for h in holdings[:10])
                if top_10 < 40:
                    score += 10
                elif top_10 > 60:
                    score -= 10
            
            # AUM bonus
            if fund.aum:
                if fund.aum > 5000:
                    score += 10
                elif fund.aum > 1000:
                    score += 5
            
            # Expense ratio bonus
            if fund.expense_ratio and fund.expense_ratio > 0:
                if fund.expense_ratio < 0.5:
                    score += 10
                elif fund.expense_ratio < 1.0:
                    score += 5
            
            scored_funds.append({
                'fund': fund,
                'score': score
            })
        
        # Sort by score
        scored_funds.sort(key=lambda x: x['score'], reverse=True)
        
        # Format top N
        formatted_funds = []
        for i, item in enumerate(scored_funds[:limit], 1):
            fund = item['fund']
            formatted_funds.append({
                'rank': i,
                'scheme_id': fund.id,
                'scheme_code': fund.scheme_code,
                'scheme_name': fund.scheme_name,
                'amc_name': fund.amc_name,
                'scheme_type': fund.scheme_type,
                'category': fund.category,
                'aum': fund.aum,
                'expense_ratio': fund.expense_ratio,
                'score': item['score'],
                'strengths': ['Rule-based ranking - LLM unavailable'],
                'considerations': [],
                'best_for': 'General investors'
            })
        
        return {
            'query': user_query,
            'query_understanding': 'LLM unavailable, using rule-based ranking',
            'funds': formatted_funds,
            'overall_recommendation': 'These funds are ranked using rule-based scoring. For detailed analysis, ensure LLM service is available.',
            'total_candidates_analyzed': len(candidates),
            'source': 'rule_based_fallback'
        }


def get_llm_fund_discovery() -> LLMFundDiscovery:
    """Get an instance of LLM Fund Discovery"""
    return LLMFundDiscovery()


if __name__ == "__main__":
    # Test fund discovery
    discovery = get_llm_fund_discovery()
    
    test_queries = [
        "top 5 small cap mutual funds",
        "best 3 large cap funds with low expense ratio",
        "In current scenario what is better: small cap, mid cap, or large cap?"
    ]
    
    for query in test_queries:
        print("\n" + "="*70)
        print(f"Query: {query}")
        print("="*70)
        
        result = discovery.discover_funds(query)
        
        if 'error' in result:
            print(f"❌ Error: {result['error']}")
        else:
            if result.get('query_understanding'):
                print(f"\n🤔 Understanding: {result['query_understanding']}")
            
            if result.get('market_context'):
                print(f"\n📊 Market Context: {result['market_context']}")
            
            print(f"\n📋 Recommended Funds ({len(result['funds'])}):")
            for fund in result['funds']:
                print(f"\n{fund['rank']}. {fund['scheme_name']} (Score: {fund['score']})")
                print(f"   AMC: {fund['amc_name']}")
                print(f"   Type: {fund['scheme_type']} | Category: {fund['category']}")
                
                if fund.get('strengths'):
                    print(f"   Strengths:")
                    for strength in fund['strengths']:
                        print(f"   ✓ {strength}")
                
                if fund.get('best_for'):
                    print(f"   Best For: {fund['best_for']}")
            
            if result.get('overall_recommendation'):
                print(f"\n💡 Overall: {result['overall_recommendation']}")
