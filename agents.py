import pandas as pd
import numpy as np
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_groq import ChatGroq
from typing import TypedDict, Annotated, Sequence
import operator,json
from langchain_core.messages import BaseMessage
from langchain_core.tools import tool
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage
from langchain.schema import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.utilities.sql_database import SQLDatabase
import re
import ast
from langchain.output_parsers import PydanticOutputParser
from langchain.schema import OutputParserException
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command, interrupt
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field
import operator,json
from dotenv import load_dotenv
import psycopg2
from datetime import datetime
from mysql.connector import connection, Error
from typing import List,Dict, Any, Union, Optional
from decimal import Decimal
from langchain_core.tools import tool
from bs4 import BeautifulSoup
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from sqlalchemy import create_engine, inspect, text
from typing import Dict, Any, List
import io
import json
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import uuid
from reportlab.lib import colors
import uuid
import os
import io
import base64
from bs4 import BeautifulSoup
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    Image,
)
from io import BytesIO
from bs4 import BeautifulSoup
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    Paragraph, Table, TableStyle, Spacer, Image as RLImage,
    Frame, BaseDocTemplate, PageTemplate
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT



# Load environment variables from the .env file
load_dotenv()



# Now, access the API key
api_key = os.getenv("GROQ_API_KEY")
# Get log insertion database credentials from .env
DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_PORT = os.getenv("DB_PORT")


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


# Database connection details
DB_CONFIG = {
    "host": DB_HOST,
    "database": DB_NAME,
    "user": DB_USER,
    "password": DB_PASSWORD,
    "port": DB_PORT
}


#==================================== schema agent ==============================================#

@tool
def schema_extraction_tool(user_message: str) -> Dict[str, Any]:
    """Extracts a minimal schema: table names, columns, FKs, and two sample rows per table."""

    db_url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    engine = create_engine(db_url)
    inspector = inspect(engine)

    schema_info = {}
    relationships = {}
    table_names = inspector.get_table_names()

    for table in table_names:
        columns = inspector.get_columns(table)
        foreign_keys = inspector.get_foreign_keys(table)

        # Column name and type only
        column_info = [
            {"name": col["name"], "type": str(col["type"])}
            for col in columns
        ]

        # Add columns + sample rows
        schema_info[table] = {
            "columns": column_info,
            "sample_data": _get_sample_data(engine, table, 10)
        }

        # Add foreign key relationships
        relationships[table] = [
            {
                "from_column": fk["constrained_columns"][0],
                "to_table": fk["referred_table"],
                "to_column": fk["referred_columns"][0]
            }
            for fk in foreign_keys if fk["referred_table"]
        ]

    engine.dispose()

    return {
        "tables": schema_info,
        "relationships": relationships
    }

# Helper: Get sample rows from table
def _get_sample_data(engine, table: str, limit: int = 10) -> List[Dict]:
    with engine.connect() as conn:
        result = conn.execute(text(f'SELECT * FROM "{table}" LIMIT {limit}'))
        columns = result.keys()
        return [dict(zip(columns, row)) for row in result.fetchall()]



def generate_table_descriptions(schema: dict) -> dict:
    """
    Generates richer semantic descriptions for each table using:
    - Column names and types
    - Sample values (if present)
    - Relationship metadata
    """
    descriptions = {}
    tables = schema["tables"]
    relationships = schema.get("relationships", {})

    for table_name, table_info in tables.items():
        cols = table_info.get("columns", [])
        samples = table_info.get("sample_data", [])

        col_parts = []
        for col in cols:
            name = col["name"]
            sample_value = ""
            # Try to show a sample value if available
            if samples and name in samples[0]:
                val = samples[0][name]
                sample_value = f" (e.g., {val})"
            col_parts.append(f"{name} {sample_value}")

        col_summary = ", ".join(col_parts)

        # Check inbound/outbound relationships
        outbound = relationships.get(table_name, [])
        inbound = [
            from_table
            for from_table, rels in relationships.items()
            for rel in rels
            if rel["to_table"] == table_name
        ]

        rel_summary = []
        if outbound:
            rel_summary.append(f"links to {', '.join(set([rel['to_table'] for rel in outbound]))}")
        if inbound:
            rel_summary.append(f"linked from {', '.join(set(inbound))}")
        rel_text = f" | Relationships: {', '.join(rel_summary)}" if rel_summary else ""

        descriptions[table_name] = f"'{table_name}' contains columns: {col_summary}{rel_text}"

    return descriptions


def SchemaAgent(state: AgentState) -> AgentState:
    user_query = state["input_msg"][-1].content if isinstance(state["input_msg"][-1], HumanMessage) else state["input_msg"][-1]

    # Step 1: Extract full schema from database
    schema_result = schema_extraction_tool.invoke(user_query)

    full_schema = {
        "tables": schema_result["tables"],
        "relationships": schema_result["relationships"]
    }

    # Step 2: Generate table descriptions
    table_descriptions = generate_table_descriptions(full_schema)

    
    table_names = list(table_descriptions.keys())

    # Step 3: Ask LLM to pick most relevant table(s)
    table_desc_text = "\n".join([f"{tbl}: {desc}" for tbl, desc in table_descriptions.items()])

    selection_prompt = ChatPromptTemplate.from_messages([
        ("system",
         "You are a smart database assistant. The user query may be written in Bangla language. "
         "Your task is to understand the query (even if it is in Bangla) and select the most relevant table names "
         "from the list below. ONLY return the table names in a valid JSON array in English. "
         "Example: [\"customers\", \"orders\"]"),
        ("human", "User query: {query}\n\nTable Descriptions:\n{descriptions}")
    ])

    table_selector = selection_prompt | llm

    try:
        response = table_selector.invoke({
            "query": user_query,          # <-- Bangla query passes directly
            "descriptions": table_desc_text
        })

        raw_output = response.content.strip()

        # Try to parse valid JSON list
        if raw_output.startswith("[") and raw_output.endswith("]"):
            selected_tables = json.loads(raw_output)
        else:
            # Fallback: try to extract table names manually
            print("⚠️ Unexpected format from LLM:", raw_output)
            selected_tables = [
                t.strip().strip('"').strip("'")
                for t in re.split(r",|\n|;", raw_output)
                if t.strip() in table_names
            ]
    except Exception as e:
        print("❌ Error during table selection:", e)
        selected_tables = []

    # Fallback to a few default tables if none were selected
    if not selected_tables:
        selected_tables = table_names[:3]

    # Step 4: Add directly related tables (via FK)
    relationships = full_schema["relationships"]
    related_tables = set(selected_tables)

    for table in selected_tables:
        for rel in relationships.get(table, []):
            related_tables.add(rel["to_table"])
        for other_table, rels in relationships.items():
            for rel in rels:
                if rel["to_table"] == table:
                    related_tables.add(other_table)

    # Step 5: Filter schema
    filtered_schema = {
        "tables": {tbl: full_schema["tables"][tbl] for tbl in related_tables if tbl in full_schema["tables"]},
        "relationships": {tbl: rels for tbl, rels in relationships.items() if tbl in related_tables}
    }


    return AgentState(
        input_msg=[HumanMessage(content=user_query)],   # keep Bangla query for record
        messages=[
            AIMessage(content=f"✅ Filtered schema prepared for relevant tables: {list(filtered_schema['tables'].keys())}")
        ],
        schema=filtered_schema
    )


#==================================== end schema agent ==============================================#

#==================================== query generate agent ==============================================#

class QueryGenerateAOutput(BaseModel):
    query: str = Field(description="Respond ONLY with the SQL code(s), and nothing else")

output_parser1 = PydanticOutputParser(pydantic_object=QueryGenerateAOutput)

def QueryGenerateAgent(state: AgentState) -> AgentState:
    user_query = state["input_msg"][-1].content
    schema = state["schema"]

    def format_table_schema(table_name, table_data):
        cols = ", ".join([f"{col['name']} ({col['type']})" for col in table_data["columns"]])
        return f"{table_name}: {cols}"

    formatted_schema = "\n".join([
        format_table_schema(table, table_data)
        for table, table_data in schema["tables"].items()
    ])

    llm_prompt = f"""
    You are a professional SQL analyst and business report generator.

    You are provided with:
    - A user request written in natural language.
    - A database schema including table names, column names/types, and sample data.

    ---

    Your job:
    1. **Carefully understand the user's request** and decide:

    If the user asks a **question**, such as:
    - "How many patients died in July?"
    - "Which employees earn above $500?"
    - "What’s the total sales for March?"
    - "Give me the top 10 paid pateint bill report"
    - "Generate the patient bill report"
    - "Give me the company sales report"
    - "Create an HR monthly performance summary"
    → Then generate **well-commented SQL queries** that answer the user question.
    → Avoid to selecting the less important information as columns or dumping raw rows which may not contribute any business impact.
    


    Focus on:
    - Calculate totals (SUM, COUNT, etc.) **only when explicitly relevant or requested**.
    - Trends (monthly/yearly totals)
    - Breakdown by key dimensions (e.g., by product, doctor, patient)
    - High-level join queries if needed (but still summarized)

    You MAY include one join-based summary query (using JOINs with lookup tables like products, doctors, etc.), but avoid raw detail unless necessary.

    Each query should cover a distinct part of the report, such as:
    - Totals or aggregations
    - Trends over time (monthly, quarterly, yearly)
    - Group-by breakdowns (e.g., by customer, department, product)
    - Top-N lists (e.g., top customers, top spenders)
    - Comparisons (e.g., received vs pending)
    - Outstanding metrics (e.g., balances, inactive records)

    → When possible, combine multiple insights into a **single, complex SQL query** using:
    - JOINs across related tables
    - GROUP BY and aggregate functions (SUM, AVG, COUNT)
    - CTEs or subqueries
    - Conditional filters (CASE, WHERE, HAVING)
    - Derived time fields like EXTRACT(MONTH FROM date)

    This helps downstream agents generate rich tabular reports efficiently.

    ---

    Output Format:
    - Each query must start with a clear comment:
    -- Query 1: ...
    -- Query 2: ...
    - The SQL should be formatted for PostgreSQL or MySQL.
    - Use only the columns and tables provided.
    - Avoid guessing if column meaning is unclear.

    Return only this JSON structure:
    {{
    "query": "<all SQL queries here, separated by comments>"
    }}

    ---

    User Request:
    \"\"\"{user_query}\"\"\"

    Database Schema:
    \"\"\"{formatted_schema}\"\"\"
    """

    response = llm.invoke(llm_prompt)

    try:
        parsed_output = output_parser1.parse(response.content)
        sql_query = parsed_output.query.strip()
    except OutputParserException:
        sql_query = ""

    return AgentState(
        input_msg=[HumanMessage(content=user_query)],
        messages=[AIMessage(content=sql_query)],
        schema=state.get("schema", {})
    )

#==================================== end query generate agent ==============================================#

#==================================== Query Execute And Report agent ==============================================#
@tool
def execute_sql_query_tool(query: str) -> dict:
    """Executes the SQL query and returns the result in tabular form (max 10 rows)."""
    db_type = os.getenv("DB_TYPE", "postgresql")  # Default to PostgreSQL

    try:
        if db_type == "postgresql":
            from sqlalchemy import create_engine
            db_url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
        elif db_type == "mysql":
            from sqlalchemy import create_engine
            db_url = f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
        else:
            return {"error": f"Unsupported DB_TYPE: {db_type}"}

        engine = create_engine(db_url)
        with engine.connect() as conn:
            result = conn.execute(text(query).execution_options(autocommit=True))
            rows = result.fetchall()
            columns = result.keys()
            preview = [dict(zip(columns, row)) for row in rows[:10]]
        
        return {"columns": columns, "rows": preview}

    except Exception as e:
        return {"error": str(e)}


@tool
def format_table_with_totals_tool(columns: List[str], rows: List[Dict]) -> str:
    """
    Formats a markdown table with totals for numeric columns, but skips ID/categorical columns.
    """
    # Only sum numeric columns that are not likely to be ID or categorical columns
    def is_total_applicable(col):
        # Numeric and not an ID/categorical column
        if not all(isinstance(row.get(col), (int, float)) for row in rows if row.get(col) is not None):
            return False
        # Skip columns named like id, _id, ...id, ..._id (case-insensitive)
        if re.search(r"(?:^|_)(id|ID)$", col):
            return False
        # Skip columns where all values are unique (likely IDs)
        values = [row.get(col) for row in rows if row.get(col) is not None]
        if len(values) == len(set(values)):
            return False
        return True

    total_cols = [col for col in columns if is_total_applicable(col)]
    totals = {col: sum(row.get(col, 0) or 0 for row in rows) for col in total_cols}

    # Build markdown table
    table_md = "| " + " | ".join(columns) + " |\n"
    table_md += "| " + " | ".join(["---"] * len(columns)) + " |\n"

    for row in rows:
        table_md += "| " + " | ".join(str(row.get(col, "")) for col in columns) + " |\n"

    if totals:
        total_row = []
        for col in columns:
            if col in totals:
                total_row.append(f"**{totals[col]:,.2f}**")
            elif col == columns[0]:
                total_row.append("**Total**")
            else:
                total_row.append("")
        table_md += "| " + " | ".join(total_row) + " |\n"

    return table_md


def QueryExecuteAndReportAgent(state: AgentState) -> AgentState:
    user_query = state["input_msg"][-1].content
    sql_code_block = state["messages"][-1].content.strip()

    # Extract all SELECT queries and optional labels
    pattern = re.compile(r"(--[^\n]*\n)?\s*(SELECT\s.*?)(?=;|--|$)", re.IGNORECASE | re.DOTALL)
    matches = pattern.findall(sql_code_block)

    if not matches:
        return AgentState(
            input_msg=[HumanMessage(content=user_query)],
            messages=[AIMessage(content="No SQL queries found to execute.")],
            schema=state.get("schema", {})
        )

    results_summary = []

    for i, (label, query) in enumerate(matches, start=1):
        label = label.strip() if label else f"-- Query {i}"
        query = query.strip()

        db_result = execute_sql_query_tool.invoke(query)

        if "error" in db_result:
            results_summary.append(f"{label}\n❌ Error: {db_result['error']}")
            continue

        rows = db_result.get("rows", [])
        columns = db_result.get("columns", [])

        if not rows:
            results_summary.append(f"{label}\nℹ️ Query executed successfully but returned no results.")
            continue

        # Format with total row if numeric columns exist
        table_md = format_table_with_totals_tool.invoke({"columns": columns, "rows": rows})
        results_summary.append(f"{label}\n{table_md}")



    report_text = "\n\n".join(results_summary)
    
    final_report_prompt = f"""
    You are a professional data analyst preparing a concise, executive-style business report table based on SQL query output.

    ---

    User Request:
    \"\"\"{user_query}\"\"\"

    Raw Query Output:
    {report_text}

    ---

    Instructions:

    Carefully review the **Raw Query Output** and generate **only one final summary table** tailored to the business question.

    **Strict Rules:
    - Do **not include** any columns showing **repeated aggregation values** per row (e.g., total_bill, average_bill in every row).
    - Do **not include** technical helper columns like row numbers (e.g., row_num, rank, etc.).
    - Do **not include** any information that is not helpful or meaningful for business decision-making.
    - Do **not create new columns** with names like `total_*`, `avg_*`, etc.
    - **Never output the literal strings** "Total/Average", "Total-Avg", "Avg/Total", or similar combined labels.
    - Do **not** fabricate values. If a correct overall value cannot be derived from the Raw Query Output (e.g., only group averages with no weights), don't add this row or information.

    **Must Do:
    - Show all aggregations (like totals or averages) **only once in the footer row** of each relevant numeric column.
    - Keep the table focused, clean, and intuitive — suitable for dashboards or PDF summaries.
    - Label columns clearly and consistently
    - If date is present as numeric values like 7 or 8(month), don't show the 7 or 8 ,show the month name.
    - **If the user asked for overall report or summary:
        - Try to add aggregation matrics representation on the output table.
        - Try to add the information that present the overall insight like category wise aggregations and more.
        - Avoid showing some portion of the data  for example if the 1000 userID present then it is not possible to show the 1000 userid reprentaion so don't show the some userid information, show the aggregations that represnt the all userid information.   
        - While marging the multiple queries information into one summarize table keep only **relevant** and **interpretable** fields.
        - Avoid dumping raw rows like customer lists, user IDs, etc.
        - **Avoid to adding the less important information as columns or dumping raw rows like customer lists, user IDs, row count, someone id or name, top n number, total bill, avg amont, except the user explicitly asked to add.

    - **If the user asked a specific question**, return only what is necessary to answer that, plus any relevant aggregations (totals, averages).
        - Avoid to adding the less important information as columns or dumping raw rows which may not contribute any business impact.
        
    - Use aligned **monospaced plain-text table** formatting with borders and spacing.

    Output Format:
    - Output exactly **one** summary table in monospaced plain-text.
    - Table must be aligned and professional — no markdown, no extra explanations, no multiple tables.

    Reminder: Your response must be the final formatted table only — do not include any commentary, description, or extra text.
    """


    response = llm.invoke(final_report_prompt)

    return AgentState(
        messages=[AIMessage(content=response.content)],
        input_msg=[HumanMessage(content=user_query)],
    )

#==================================== end Query Execute And Report agent ==============================================#

# ==================================== Chart And Insight Generation Agent ==============================================#



def ChartAndInsightsAgent(state: AgentState, image_dir="report_charts") -> AgentState:
    markdown_table = state["messages"][-1].content.strip()

    # Step 1: Use LLM to convert markdown to CSV
    csv_prompt = f"""
    You are a CSV extraction assistant.

    The user has provided a markdown-style table that includes:
    - A valid rectangular section with consistent rows (e.g., Patient, Bill, Month, etc.)
    - Extra rows that contain summaries such as "Total", "Average", month subtotals, or group breakdowns, which do NOT follow the column structure.

    Your task:
    - Analyze the markdown table carefully
    - Extract and return ONLY the clean, consistent rectangular portion of the table — rows that match the column structure
    - IGNORE rows like "Total", "Average", subtotals, or grouped summaries
    - Do NOT guess or include invented rows and columns name
    - Return your result ONLY as plain CSV — no extra text, no code blocks, no markdown

    Markdown table:
    \"\"\"
    {markdown_table}
    \"\"\"
    """
    csv_text = llm.invoke(csv_prompt).content.strip()

    try:
        df = pd.read_csv(io.StringIO(csv_text))
    except Exception as e:
        return AgentState(
            input_msg=state["input_msg"],
            messages=[AIMessage(content=f"Skipping...")],
            schema=state.get("schema", {})
        )

    if df.empty:
        return AgentState(
            input_msg=state["input_msg"],
            messages=[AIMessage(content="Skipping...")],
            schema=state.get("schema", {})
        )

    # Step 2: Check for categorical columns
    categorical_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
    if not categorical_cols:
        # No categorical columns → skip chart generation
        return AgentState(
            input_msg=state["input_msg"],
            messages=[
                AIMessage(content=markdown_table),
                AIMessage(content=json.dumps({"chart_paths": []}))
            ],
            schema=state.get("schema", {})
        )

    # Step 3: Ask LLM to generate matplotlib chart code
    eda_prompt = f"""
    You are a Python data analyst. Based on the following DataFrame `df`, generate matplotlib code to create up to two insightful charts for a business report.

    Requirements:
    - Use only matplotlib (no seaborn or other libraries)
    - Charts must be of the following types only: bar chart or pie chart
    - Do NOT use plt.show() or plt.savefig()
    - Store each chart in a variable named fig1, fig2, etc.
    - Use categorical columns (like Month, Region, Bill Range, etc.) on the X-axis or as groupings if available
    - For numeric values, show totals or distributions
    - Do NOT use any other chart types (e.g., line, scatter)
    - Do not guess the column name as the figure title.
    - Do not generate any code generation chart that are not usefull or not meaningful, if data not usefull for generate chart then skip.
    Return only valid Python code. No explanation, no markdown, no comments.

    Data preview:
    {df.head().to_string()}
    Columns: {list(df.columns)}
    """
    eda_code = llm.invoke(eda_prompt).content.strip()

    # Step 4: Extract code from markdown-style or mixed response
    code_blocks = re.findall(r"```(?:python)?(.*?)```", eda_code, re.DOTALL)
    if code_blocks:
        eda_code = code_blocks[0].strip()
    else:
        eda_code = eda_code.split("In this code:")[0].strip()

    # Step 5: Syntax check + execute
    try:
        ast.parse(eda_code)
        local_vars = {'df': df}
        exec(eda_code, {"plt": plt}, local_vars)
        figures = [val for val in local_vars.values() if isinstance(val, Figure)]
    except SyntaxError as se:
        return AgentState(
            input_msg=state["input_msg"],
            messages=[AIMessage(content=f"❌ LLM-generated chart code has syntax error:\n```\n{eda_code}\n```\n\nError: {se}")],
            schema=state.get("schema", {})
        )
    except Exception as e:
        return AgentState(
            input_msg=state["input_msg"],
            messages=[AIMessage(content=f"❌ Failed to execute generated chart code:\n```\n{eda_code}\n```\n\nError: {e}")],
            schema=state.get("schema", {})
        )

    # Step 6: Save figures to directory
    os.makedirs(image_dir, exist_ok=True)
    chart_paths = []
    for i, fig in enumerate(figures, start=1):
        filename = f"{uuid.uuid4().hex[:8]}_chart_{i}.png"
        path = os.path.join(image_dir, filename)
        fig.savefig(path, bbox_inches='tight')
        chart_paths.append(path)

    # Step 7: Return markdown and image file paths
    return AgentState(
        input_msg=state["input_msg"],
        messages=[
            AIMessage(content=markdown_table),
            AIMessage(content=json.dumps({"chart_paths": chart_paths}))
        ],
        schema=state.get("schema", {})
    )

#==================================== end Chart And Insight Generation Agent ==============================================#

#==================================== PDF Report Generation Agent ==============================================#

def MarkdownToPDFReportAgent(state: "AgentState", output_dir="pdf_reports", logo_path="image.png") -> "AgentState":
    markdown_table = ""
    chart_paths = []

    # Extract markdown and chart paths
    for msg in state["messages"]:
        if isinstance(msg.content, str) and "| " in msg.content:
            markdown_table = msg.content.strip()
        elif isinstance(msg.content, str):
            try:
                parsed = json.loads(msg.content)
                if "chart_paths" in parsed:
                    chart_paths = parsed["chart_paths"]
            except:
                pass

    # Prompt LLM to convert markdown to HTML-like layout
    html_prompt = f"""
    You are an HTML layout assistant for PDF generation.

    Create a layout with the following:
    - A section with a table converted from the markdown below
    - Charts (if available) stacked below the table
    - Background color: light gray (#f0f0f0)
    - Title: "DB-Bot by Asif Pervez Polok"

    Markdown:
    \"\"\"
    {markdown_table}
    \"\"\"

    Images:
    {chart_paths if chart_paths else 'No charts available'}
    """
    html_report = llm.invoke(html_prompt).content.strip()
    soup = BeautifulSoup(html_report, "html.parser")

    # Extract content
    table_tag = soup.find("table")
    rows = []
    if table_tag:
        for tr in table_tag.find_all("tr"):
            cells = tr.find_all(["td", "th"])
            rows.append([c.get_text(strip=True) for c in cells])

    subtitle = soup.find("h3")

    # Setup PDF output
    os.makedirs(output_dir, exist_ok=True)
    filename = f"{uuid.uuid4().hex[:8]}_report.pdf"
    filepath = os.path.join(output_dir, filename)
    styles = getSampleStyleSheet()

    # ---- Custom One-Page Template with background and footer ----
    class OnePageDocTemplate(BaseDocTemplate):
        def __init__(self, filename, **kwargs):
            super().__init__(filename, pagesize=letter, **kwargs)
            frame = Frame(
                40, 40,  # margins
                self.pagesize[0] - 80,
                self.pagesize[1] - 80,
                leftPadding=10, bottomPadding=10, rightPadding=10, topPadding=10
            )
            self.addPageTemplates(PageTemplate(frames=[frame], onPage=self.draw_background))

        def draw_background(self, canvas, doc):
            canvas.saveState()
            # Background color
            canvas.setFillColor(colors.HexColor("#f0f0f0"))
            canvas.rect(0, 0, self.pagesize[0], self.pagesize[1], fill=1, stroke=0)
            # Footer (Powered by mPower)
            footer_text = '<font color="#34a853">Developed by</font> ' \
                          '<font color="#ea4335">Asif</font> ' \
                          '<font color="#fbbc05">Pervez</font> ' \
                          '<font color="#ea4335">Polok</font>'
            footer_style = ParagraphStyle(
                name="FooterStyle",
                fontName="Helvetica-Bold",
                fontSize=10,
                alignment=TA_RIGHT
            )
            p = Paragraph(footer_text, footer_style)
            w, h = p.wrap(doc.width, doc.bottomMargin)
            p.drawOn(canvas, doc.pagesize[0] - w - 40, 25)  # bottom-right corner
            canvas.restoreState()

    doc = OnePageDocTemplate(filepath)
    elements = []

    # ---- Logo on left ----
    if os.path.exists(logo_path):
        try:
            logo = RLImage(logo_path, width=60, height=60)
            logo.hAlign = 'LEFT'
            elements.append(logo)
        except:
            pass


    # Optional subtitle
    if subtitle:
        elements.append(Spacer(1, 10))
        elements.append(Paragraph(subtitle.get_text(strip=True), styles["Title"]))
        elements.append(Spacer(1, 12))

    # ---- Table centered ----
    if rows:
        table = Table(rows, hAlign="CENTER")
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('BACKGROUND', (0, 1), (-1, -2), colors.whitesmoke),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ]))
        elements.append(table)

    # ---- Charts stacked below table ----
    if chart_paths:
        for path in chart_paths:
            if os.path.exists(path):
                img = RLImage(path, width=250, height=180)
                elements.append(Spacer(1, 15))
                elements.append(img)

    # Build PDF (single page)
    doc.build(elements)

    return state.__class__(
        input_msg=state["input_msg"],
        messages=state["messages"] + [AIMessage(content=f"PDF report generated: `{filepath}`")],
        schema=state.get("schema", {})
    )

#==================================== end PDF Report Generation Agent ==============================================#

