from flask import Flask, render_template, request, send_file, jsonify
import os
import uuid
from agents import AgentState
from workflow import app as langgraph_app
from langchain_core.messages import HumanMessage
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'

# Ensure PDF reports directory exists
PDF_REPORTS_DIR = "pdf_reports"
os.makedirs(PDF_REPORTS_DIR, exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/generate-report', methods=['POST'])
def generate_report():
    try:
        user_query = request.json.get('query', '').strip()
        
        if not user_query:
            return jsonify({'error': 'Query cannot be empty'}), 400

        # Execute the LangGraph workflow
        result = langgraph_app.invoke({
            "input_msg": [HumanMessage(content=user_query)]
        })

        # Extract the PDF file path from the final message
        pdf_path = None
        for message in result.get('messages', []):
            if 'PDF report generated:' in message.content:
                # Extract the file path from the message
                import re
                match = re.search(r'`(.+\.pdf)`', message.content)
                if match:
                    pdf_path = match.group(1)
                    break

        if pdf_path and os.path.exists(pdf_path):
            return jsonify({
                'success': True,
                'pdf_url': f'/view-pdf?file={os.path.basename(pdf_path)}',
                'message': 'Report generated successfully!'
            })
        else:
            return jsonify({
                'error': 'PDF generation failed or file not found'
            }), 500

    except Exception as e:
        return jsonify({'error': f'An error occurred: {str(e)}'}), 500

@app.route('/view-pdf')
def view_pdf():
    filename = request.args.get('file', '')
    if not filename:
        return "File parameter required", 400
    
    pdf_path = os.path.join(PDF_REPORTS_DIR, filename)
    
    if not os.path.exists(pdf_path):
        return "PDF file not found", 404
    
    return send_file(pdf_path, mimetype='application/pdf')

@app.route('/list-reports')
def list_reports():
    """List all available PDF reports"""
    try:
        pdf_files = []
        for file in os.listdir(PDF_REPORTS_DIR):
            if file.endswith('.pdf'):
                pdf_files.append({
                    'name': file,
                    'url': f'/view-pdf?file={file}',
                    'size': os.path.getsize(os.path.join(PDF_REPORTS_DIR, file))
                })
        return jsonify({'reports': pdf_files})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)






#How many movies has each actor played in?

#How many movies has each customer rented?

#Rental Count and Revenue by Genre and Date

#What are the top 5 most frequently rented films?

#How many films are available in each rating category (G, PG, PG-13, etc.)?
