from agents import (schema_extraction_tool, generate_table_descriptions, SchemaAgent, QueryGenerateAOutput, QueryGenerateAgent,
                    execute_sql_query_tool, format_table_with_totals_tool, QueryExecuteAndReportAgent,ChartAndInsightsAgent,
                    MarkdownToPDFReportAgent
                    )
import pandas as pd
import numpy as np
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_groq import ChatGroq
from typing import TypedDict, Annotated, Sequence
import operator,json
from langchain_core.messages import BaseMessage
import os
from langchain_core.tools import tool
import re
from langchain.output_parsers import PydanticOutputParser
from langchain.schema import OutputParserException
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command, interrupt
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import psycopg2
from datetime import datetime
import mysql.connector


# Load environment variables from the .env file
load_dotenv()



# Now, access the API key
api_key = os.getenv("GROQ_API_KEY")


llm = ChatGroq(
    api_key=os.environ["GROQ_API_KEY"],
    temperature=0,
    model_name="llama-3.3-70b-versatile"
)


# define agent state
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    input_msg: Annotated[Sequence[BaseMessage], operator.add]
    schema: dict


output_parser1 = PydanticOutputParser(pydantic_object=QueryGenerateAOutput)


graph = StateGraph(AgentState)

graph.add_node("SchemaAgent", SchemaAgent)
graph.add_node("QueryGenerateAgent", QueryGenerateAgent)
graph.add_node("QueryExecuteAndReportAgent", QueryExecuteAndReportAgent)
graph.add_node("GenerateEDAFiguresAgent", ChartAndInsightsAgent)
graph.add_node("MarkdownToPDFReportAgent", MarkdownToPDFReportAgent)


graph.set_entry_point("SchemaAgent")

graph.add_edge("SchemaAgent", "QueryGenerateAgent")
graph.add_edge("QueryGenerateAgent", "QueryExecuteAndReportAgent")
graph.add_edge("QueryExecuteAndReportAgent", "GenerateEDAFiguresAgent")
graph.add_edge("GenerateEDAFiguresAgent", "MarkdownToPDFReportAgent")
graph.add_edge("MarkdownToPDFReportAgent", END)

app = graph.compile()
