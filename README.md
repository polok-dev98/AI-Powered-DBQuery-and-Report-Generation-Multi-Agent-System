![NeuroReport Logo](/home/asif/Pictures/Screenshots/Screenshot from 2025-10-23 16-03-52.png)

# NeuroReport: Report Generator

## Project Title
**NeuroReport** - AI-Powered Database Query and Report Generation Multi-Agent System

## About the Project

**NeuroReport** is an intelligent AI-powered Multi-Agent system that transforms natural language queries (in both English and Bangla) into comprehensive business reports(PDF format). The system leverages advanced language models and a multi-agent workflow to understand user requests, automatically discover and filter relevant database tables through semantic schema analysis, generate optimized SQL queries, execute them against databases, analyze results, and produce professional PDF reports with charts and insights.

### Key Features
- **Natural Language Processing**: Deep understanding of queries in English and Bangla with business context awareness
- **Multi-Agent Architecture**: Specialized agents for schema analysis, query generation, execution, visualization, and reporting
- **Intelligent Schema Navigation**: Automatic identification of relevant tables through semantic analysis and relationship mapping
- **Context-Aware Processing:**: Interprets user intent and business context for precise results
- **Automated SQL Generation**: Converts natural language to optimized, secure SQL queries with proper joins and aggregations
- **Smart Data Visualization**: Automatic chart selection and generation based on data types and business context
- **Professional PDF Reports**: Professional PDF reports with embedded charts, tables, and executive summaries
- **Database Agnostic**: Supports both PostgreSQL and MySQL databases
- **Real-time Processing**: Streamlined workflow from query input to comprehensive PDF report delivery
- **Report History & Management**: Tracking all of the previous generated reports from frontend.

## Workspace Structure

```
db-bot-project/
├── 📁 static/                   # Frontend static files
│   ├── style.css               # CSS styles for the web interface
│   └── script.js               # JavaScript for frontend functionality
├── 📁 templates/                # Flask templates
│   └── index.html              # Main web interface
├── 🔧 agents.py                 # Core agent implementations
├── 🔧 workflow.py               # LangGraph workflow definition
├── 🌐 app.py                    # Flask web application
├── 🐳 Dockerfile                # Docker container configuration
├── 📋 requirements.txt          # Python dependencies
├── 🔒 .env                      # Environment variables (create this)
├── 🚫 .gitignore                # Git ignore rules
├── 🚫 .dockerignore             # Docker ignore rules
└── 📖 README.md                 # This file
```

## Detailed Code Implementation

### Core Files Description

#### 1. `agents.py` - Multi-Agent System
Contains all the specialized agents that work together:

- **Schema Agent**: Extracts and filters database schema based on query relevance
- **Query Generation Agent**: Converts natural language to SQL queries
- **Query Execution Agent**: Runs SQL and formats results with business insights
- **Chart Generation Agent**: Creates visualizations from tabular data
- **PDF Report Agent**: Generates professional PDF reports with charts

#### 2. `workflow.py` - LangGraph Workflow
Defines the sequential workflow connecting all agents:

```
SchemaAgent → QueryGenerateAgent → QueryExecuteAndReportAgent → GenerateEDAFiguresAgent → MarkdownToPDFReportAgent
```

#### 3. `app.py` - Flask Web Application
Provides REST API endpoints and web interface:
- `/` - Main web interface
- `/generate-report` - API endpoint for report generation
- `/view-pdf` - PDF viewing endpoint
- `/list-reports` - API for listing generated reports

#### 4. Frontend Files
- `templates/index.html` - Responsive web interface
- `static/style.css` - Modern CSS with gradient design
- `static/script.js` - AJAX functionality and UI interactions

## Agent Responsibilities

### 1. **Schema Agent** (`SchemaAgent`)
**Purpose**: Understands the database structure and selects relevant tables
- Extracts complete database schema with tables, columns, and relationships
- Generates semantic descriptions of each table
- Uses LLM to identify tables relevant to the user query
- Includes related tables via foreign key relationships
- **Input**: Natural language query
- **Output**: Filtered database schema

### 2. **Query Generation Agent** (`QueryGenerateAgent`)
**Purpose**: Converts natural language to executable SQL
- Analyzes user intent and schema information
- Generates optimized, commented SQL queries
- Handles aggregations, joins, and business logic
- Ensures SQL follows database best practices
- **Input**: User query + filtered schema
- **Output**: SQL query code

### 3. **Query Execution & Report Agent** (`QueryExecuteAndReportAgent`)
**Purpose**: Executes SQL and creates business-ready summaries
- Executes generated SQL queries safely
- Formats results with automatic totals for numeric columns
- Filters out technical/irrelevant columns
- Creates executive-style summary tables
- **Input**: SQL queries
- **Output**: Formatted markdown tables

### 4. **Chart & Insights Agent** (`ChartAndInsightsAgent`)
**Purpose**: Generates data visualizations
- Converts markdown tables to structured data
- Identifies categorical columns suitable for visualization
- Generates matplotlib code for charts (bar/pie charts)
- Saves charts as image files
- **Input**: Markdown tables
- **Output**: Chart images and metadata

### 5. **PDF Report Agent** (`MarkdownToPDFReportAgent`)
**Purpose**: Creates professional PDF documents
- Converts markdown tables to PDF format
- Integrates generated charts into the report
- Applies professional styling and layout
- Adds headers, footers, and branding
- **Input**: Markdown tables + chart images
- **Output**: PDF report file

## How to Install and Run the Project

### Prerequisites
- Python 3.10+
- PostgreSQL or MySQL database
- Groq API account
- Docker (optional)

### Method 1: Local Development

1. **Clone and setup**:
```bash
git clone <repository-url>
cd db-bot-project
```

2. **Create virtual environment**:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install -r requirements.txt
```

4. **Environment configuration**:
Create `.env` file:
```env
GROQ_API_KEY=your_groq_api_key_here
DB_HOST=localhost
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_PORT=5432
DB_TYPE=postgresql
```

5. **Run the application**:
```bash
python app.py
```

6. **Access the application**:
Open http://localhost:5000 in your browser

### Method 2: Docker Deployment

1. **Build and run with Docker**:
```bash
docker build -t db-bot-app .
docker run -p 5000:5000 --env-file .env db-bot-app
```

### Method 3: Development with Database

1. **Start PostgreSQL with Docker**:
```bash
docker run --name db-bot-postgres -e POSTGRES_DB=your_db -e POSTGRES_USER=your_user -e POSTGRES_PASSWORD=your_password -p 5432:5432 -d postgres:15
```

2. **Update .env with database credentials**

3. **Run the application**

## Input and Output Section

### Input Examples
*(To be populated with actual examples)*
- Natural language queries in English or Bangla
- Database connection parameters
- Report configuration preferences

### Output Examples
*(To be populated with actual examples)*
- Professional PDF reports
- Data visualizations and charts
- Formatted business summaries
- SQL query execution results

## Technology Used

### Backend Technologies
- **Python 3.10** - Core programming language
- **Flask** - Web framework
- **LangGraph** - Multi-agent workflow orchestration
- **LangChain** - LLM integration framework
- **Groq API** - High-performance LLM inference
- **SQLAlchemy** - Database abstraction layer
- **PostgreSQL/MySQL** - Database systems

### Data Processing & Visualization
- **Pandas** - Data manipulation and analysis
- **Matplotlib** - Chart and visualization generation
- **ReportLab** - PDF report generation
- **BeautifulSoup** - HTML parsing

### Frontend Technologies
- **HTML5** - Markup language
- **CSS3** - Styling with modern features
- **JavaScript** - Client-side interactivity
- **Responsive Design** - Mobile-friendly interface

### Deployment & Containerization
- **Docker** - Containerization platform
- **Docker Compose** - Multi-container orchestration

### Development Tools
- **Git** - Version control
- **Virtual Environment** - Dependency isolation
- **Environment Variables** - Configuration management

## Developed by
**Asif Pervez Polok**

---