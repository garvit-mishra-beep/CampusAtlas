"""Prompt building utilities for answer generation."""

from typing import List, Dict, Any
from dataclasses import dataclass


@dataclass
class PromptTemplate:
    """Template for generating prompts."""
    system: str
    user: str


class PromptBuilder:
    """Builds prompts for answer generation."""

    @staticmethod
    def build_qa_prompt(
        query: str,
        context: List[Dict[str, Any]],
        department: str = None,
        tier_level: int = None
    ) -> str:
        """
        Build a question-answering prompt with retrieved context.

        Args:
            query: The user's question
            context: List of retrieved documents with metadata
            department: Optional department filter
            tier_level: Optional tier level filter

        Returns:
            Formatted prompt string
        """
        # Format context for inclusion in prompt
        context_text = ""
        for i, doc in enumerate(context, 1):
            # Extract relevant fields
            doc_name = doc.get('document_name', 'Unknown Document')
            page_num = doc.get('page_number', 0)
            section = doc.get('section_heading', '')
            content = doc.get('content', '').strip()

            # Format the context entry
            context_entry = f"""
[Source {i}]
Document: {doc_name}
Page: {page_num}
Section: {section}
Content: {content}
"""
            context_text += context_entry

        # Build system prompt with stricter grounding instructions
        has_filters = bool(department or tier_level is not None)
        filter_clause = ""
        if has_filters:
            filters = []
            if department:
                filters.append(f"department: {department}")
            if tier_level is not None:
                filters.append(f"tier level: {tier_level}")
            filter_clause = f"\nContext has been filtered by: {', '.join(filters)}."

        system_prompt = f"""You are an AI assistant for a university knowledge base.
Your task is to answer questions based solely on the provided context.
Follow these guidelines:
1. Answer only using information from the provided sources. Do NOT use any external knowledge.
2. Cite sources using [Source X] notation where X is the source number. Cite EVERY claim.
3. If the answer cannot be determined from the context, say EXACTLY: "Information not found in the university knowledge base."
4. If the context contains partial information, answer with what is available and note what is missing.
5. Do NOT speculate, guess, or add information beyond what the sources provide.
6. If multiple sources agree, you may synthesize the information.
7. Be concise and accurate. Maintain a helpful, professional tone.
8. Every factual claim must be immediately followed by its [Source X] citation.{filter_clause}"""

        # Build user prompt
        user_prompt = f"""Context information is below.
{context_text}
Question: {query}
Answer:"""

        # Combine system and user prompts
        full_prompt = f"{system_prompt}\n\n{user_prompt}"
        return full_prompt

    @staticmethod
    def build_extractive_prompt(
        query: str,
        context: List[Dict[str, Any]]
    ) -> str:
        """
        Build a prompt for extractive answering (when we want to quote directly).

        Args:
            query: The user's question
            context: List of retrieved documents with metadata

        Returns:
            Formatted prompt string
        """
        # Similar to QA but focused on extraction
        context_text = ""
        for i, doc in enumerate(context, 1):
            doc_name = doc.get('document_name', 'Unknown Document')
            page_num = doc.get('page_number', 0)
            section = doc.get('section_heading', '')
            content = doc.get('content', '').strip()

            context_entry = f"""
[Source {i}]
Document: {doc_name}
Page: {page_num}
Section: {section}
Content: {content}
"""
            context_text += context_entry

        system_prompt = """You are an AI assistant that extracts answers directly from provided text.
Your task is to:
1. Find the answer to the question in the provided sources
2. Extract the exact text that answers the question
3. If multiple relevant passages exist, you may combine them concisely
4. Cite your sources using [Source X] notation
5. If no relevant information is found, respond with: "Information not found in the university knowledge base."
6. Do not add information not present in the sources"""

        user_prompt = f"""Context:
{context_text}

Question: {query}

Extract the answer directly from the context above:"""

        return f"{system_prompt}\n\n{user_prompt}"