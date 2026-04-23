from flask import Flask, render_template, request, jsonify
import os
import joblib
import PyPDF2
import re
import nltk
from nltk.corpus import stopwords
from sklearn.metrics.pairwise import cosine_similarity
from werkzeug.utils import secure_filename

app = Flask(__name__)
# On Vercel, the only writable directory is /tmp
app.config['UPLOAD_FOLDER'] = '/tmp'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB limit

# Ensure upload folder exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# Get the base directory for absolute pathing
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Load ML components using absolute paths
try:
    model_path = os.path.join(BASE_DIR, 'models', 'resume_classifier.pkl')
    tfidf_path = os.path.join(BASE_DIR, 'models', 'tfidf_vectorizer.pkl')
    
    if not os.path.exists(model_path):
        print(f"ERROR: Model file not found at {model_path}")
    if not os.path.exists(tfidf_path):
        print(f"ERROR: TFIDF file not found at {tfidf_path}")
        
    model = joblib.load(model_path)
    tfidf = joblib.load(tfidf_path)
    print("Successfully loaded ML models.")
except Exception as e:
    print(f"CRITICAL ERROR loading models: {str(e)}")
    # Fallback to empty objects to prevent total crash if possible, 
    # though prediction will fail later.
    model = None
    tfidf = None

# NLTK setup: Use local bundled data to avoid runtime downloads
nltk_data_path = os.path.join(BASE_DIR, 'nltk_data')
nltk.data.path.append(nltk_data_path)
stop_words = set(stopwords.words('english'))

# Expanded skill set for better extraction
SKILL_DB = [
    # Programming Languages
    'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'php', 'ruby', 'go', 'rust', 'swift', 'kotlin',
    # Frontend
    'html', 'css', 'react', 'angular', 'vue', 'next.js', 'tailwind', 'bootstrap',
    # Backend & Databases
    'node', 'express', 'django', 'flask', 'spring boot', 'microservices', 'mongodb', 'postgresql', 'mysql', 'redis', 'firebase',
    # Data Science & ML
    'machine learning', 'data science', 'deep learning', 'nlp', 'pandas', 'numpy', 'scikit-learn', 'tensorflow', 'pytorch', 'keras',
    # Cloud & DevOps
    'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'jenkins', 'git', 'github', 'terraform', 'ansible',
    # Business & Soft Skills
    'project management', 'agile', 'scrum', 'sales', 'marketing', 'seo', 'negotiation', 'recruitment', 'payroll', 'onboarding',
    # Tools
    'tableau', 'powerbi', 'excel', 'figma', 'jira', 'rest api', 'graphql'
]

def clean_text(text):
    text = text.lower()
    text = re.sub(r'[^a-z\s]', '', text)
    words = text.split()
    words = [w for w in words if w not in stop_words]
    return ' '.join(words)

def extract_text_from_pdf(file_path):
    text = ""
    try:
        with open(file_path, 'rb') as f:
            pdf_reader = PyPDF2.PdfReader(f)
            for page in pdf_reader.pages:
                text += page.extract_text()
    except Exception as e:
        print(f"Error extracting PDF: {e}")
    return text

def extract_skills(text):
    text = text.lower()
    found_skills = []
    for skill in SKILL_DB:
        # Robust escaping for regex special characters (like C++)
        escaped_skill = re.escape(skill).replace(r'\\', '') # Handle double escapes
        pattern = r'\b' + escaped_skill + r'\b'
        if re.search(pattern, text):
            display_skill = skill.replace('\\', '').title()
            found_skills.append(display_skill)
    return list(set(found_skills))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/predict', methods=['POST'])
def predict():
    if 'resume' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['resume']
    job_role = request.form.get('job_role', '').strip()
    job_description = request.form.get('job_description', '').strip()

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if file:
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)

        # Extract text based on file type
        if filename.endswith('.pdf'):
            resume_text = extract_text_from_pdf(file_path)
        else:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                resume_text = f.read()

        cleaned_resume = clean_text(resume_text)
        
        # 1. Classification (Suitable vs Not Suitable)
        resume_tfidf = tfidf.transform([cleaned_resume])
        predicted_category = model.predict(resume_tfidf)[0]
        
        # Improved suitability logic: Check if any key words from the target role are in the predicted category or vice-versa
        job_role_words = set(job_role.lower().replace('developer', 'develop').split())
        predicted_category_words = set(predicted_category.lower().replace('development', 'develop').split())
        
        is_suitable = bool(job_role_words & predicted_category_words) or (job_role.lower() in predicted_category.lower())
        
        # 2. Match Score (Cosine Similarity with JD)
        common_keywords = []
        if job_description:
            cleaned_jd = clean_text(job_description)
            jd_tfidf = tfidf.transform([cleaned_jd])
            similarity_score = cosine_similarity(resume_tfidf, jd_tfidf)[0][0]
            match_score = round(similarity_score * 100, 2)
            
            # Extract common keywords for transparency
            jd_words = set(cleaned_jd.split())
            resume_words = set(cleaned_resume.split())
            common_keywords = sorted(list(jd_words & resume_words), key=len, reverse=True)[:15]
        else:
            # Fallback score if no JD provided
            match_score = 0

        # 3. Skills Extraction
        skills = extract_skills(resume_text)

        # 4. Recommendation
        if match_score > 70 and is_suitable:
            recommendation = "Highly Suitable"
        elif is_suitable or match_score > 50:
            recommendation = "Potentially Suitable"
        else:
            recommendation = "Not Suitable / Needs Improvement"

        return jsonify({
            'job_role': job_role if job_role else predicted_category,
            'predicted_category': predicted_category,
            'match_score': match_score,
            'skills': skills[:10], # Top 10 skills
            'recommendation': recommendation,
            'is_suitable': is_suitable,
            'common_keywords': common_keywords
        })

if __name__ == '__main__':
    app.run(debug=True)
