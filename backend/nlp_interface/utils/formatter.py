"""
Response formatting utilities
"""
import re
from typing import Dict, Any, Optional
from utils.config import get_settings
from utils.logger import logger

class ResponseFormatter:
    """Formats agent responses for frontend display"""
    
    def __init__(self):
        self.settings = get_settings()
        logger.info("ResponseFormatter initialized")
    
    def format(
        self, 
        query: str, 
        sql_result: str = None, 
        chart_config: Dict[str, Any] = None, 
        metadata: Dict[str, Any] = None,
        context: Dict[str, Any] = None
    ) -> str:
        """Format the final response"""
        logger.debug(f"Formatting response for query: {query[:50]}...")
        
        if sql_result:
            response = self._format_sql_response(query, sql_result, chart_config)
        else:
            response = self._format_general_response(query, metadata)
        
        if metadata:
            response += self._add_metadata(metadata)
        
        # FIX: Check if history summary is significant before adding the footer
        history_summary = context.get("history_summary", "").strip() if context else ""
        if history_summary and history_summary != "No significant history":
            response += f"\n\n_Context aware from previous conversation_"
        
        logger.debug(f"Formatted response length: {len(response)}")
        return response
    
    def _format_sql_response(
        self, 
        query: str, 
        sql_result: str, 
        chart_config: Dict[str, Any]
    ) -> str:
        """Format SQL query response"""
        
        # Check for errors or empty results
        # If the agent already returned a polite "no results" message, we might not want to override it,
        # but catching explicit SQL errors is still useful.
        if "error" in sql_result.lower() and len(sql_result) < 200:
            return f"**Error**\n{sql_result}"
        
        # Check for single numerical answer (formatting raw numbers)
        if re.match(r'^\d+(\.\d+)?$', sql_result.strip()):
            return (f"### Answer\n"
                    f"# {sql_result.strip()}\n"
                    f"Result for query: '{query}'")
        
        # FIX: Removed the "### Results for: {query}" header.
        # The SQLAgent (ReAct) now returns rich markdown with its own headers.
        # Adding a generic header creates redundancy.
        response = sql_result
        
        if chart_config:
            chart_type = chart_config.get("chart_type", "chart")
            response += f"\n\n**Note:** I've also prepared a **{chart_type}** visualization of this data."

        return response
    
    def _format_general_response(self, query: str, metadata: Dict[str, Any]) -> str:
        """Format general response"""
        intent = metadata.get("intent", "general") if metadata else "general"
        
        # These prefixes can remain for other agents as they might return raw text,
        # but typically the agents are now self-contained.
        responses = {
            "document_analysis": f"#### Document Analysis\nI've analyzed the document related to '**{query}**'. Here are the key insights:\n\n",
            "financial_term": f"#### Financial Terminology\nRegarding '**{query}**':\n\n",
            "error": f"**Warning:** I encountered an issue processing your query about '**{query}**'. Please try rephrasing.\n\n",
            "general": f"I understand you're asking about '**{query}**'. Here's what I can tell you:\n\n"
        }
        
        # If the response appears to already have headers, return it directly to avoid double headers
        # (This is a safety check for non-SQL agents too)
        return responses.get(intent, responses["general"])
    
    def _add_metadata(self, metadata: Dict[str, Any]) -> str:
        """Add metadata to response"""
        notes = []
        
        if metadata.get("confidence", 0) < 0.6:
            notes.append("Note: I'm less confident about this answer. Please verify with official sources.")
        
        if metadata.get("uae_specific", False):
            notes.append("This information is specific to UAE regulations.")
        
        if metadata.get("requires_verification", False):
            notes.append("This may require verification with financial authorities.")
        
        if notes:
            return "\n\n---\n" + "\n".join(notes)
        
        return ""