document.addEventListener('DOMContentLoaded', () => {
    const uploadForm = document.getElementById('upload-form');
    const resumeInput = document.getElementById('resume');
    const dropZone = document.getElementById('drop-zone');
    const fileNameDisplay = document.getElementById('file-name');
    const resultsSection = document.getElementById('results');
    const analyzeBtn = document.getElementById('analyze-btn');
    const btnText = analyzeBtn.querySelector('.btn-text');
    const loader = document.getElementById('loader');

    // Handle drag and drop
    dropZone.addEventListener('click', () => resumeInput.click());

    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });

    ['dragleave', 'drop'].forEach(event => {
        dropZone.addEventListener(event, () => dropZone.classList.remove('dragover'));
    });

    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        if (e.dataTransfer.files.length) {
            resumeInput.files = e.dataTransfer.files;
            updateFileName();
        }
    });

    resumeInput.addEventListener('change', updateFileName);

    function updateFileName() {
        if (resumeInput.files.length) {
            fileNameDisplay.textContent = `Selected: ${resumeInput.files[0].name}`;
        }
    }

    // Handle form submission
    uploadForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        if (!resumeInput.files.length) {
            alert('Please select a resume file first.');
            return;
        }

        const formData = new FormData(uploadForm);
        
        // Show loading state
        analyzeBtn.disabled = true;
        btnText.style.display = 'none';
        loader.style.display = 'block';
        resultsSection.classList.add('hidden');

        try {
            const response = await fetch('/predict', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();

            if (response.ok) {
                displayResults(data);
            } else {
                alert(data.error || 'Something went wrong during analysis.');
            }
        } catch (error) {
            console.error('Error:', error);
            alert('Failed to connect to the server.');
        } finally {
            analyzeBtn.disabled = false;
            btnText.style.display = 'block';
            loader.style.display = 'none';
        }
    });

    function displayResults(data) {
        // Update values
        document.getElementById('res-category').textContent = data.predicted_category;
        document.getElementById('res-recommendation').textContent = data.recommendation;
        document.getElementById('score-val').textContent = `${data.match_score}%`;
        
        // Update circular progress
        const scoreCircle = document.getElementById('score-circle');
        scoreCircle.style.setProperty('--percentage', `${data.match_score}%`);

        // Update badge
        const badge = document.getElementById('suitability-badge');
        badge.textContent = data.is_suitable ? 'Suitable' : 'Not Suitable';
        badge.className = `badge ${data.is_suitable ? 'suitable' : 'not-suitable'}`;

        // Update skills
        const skillsList = document.getElementById('skills-list');
        skillsList.innerHTML = '';
        data.skills.forEach(skill => {
            const tag = document.createElement('span');
            tag.className = 'skill-tag';
            tag.textContent = skill;
            skillsList.appendChild(tag);
        });

        // Update keywords
        const keywordsList = document.getElementById('keywords-list');
        keywordsList.innerHTML = '';
        data.common_keywords.forEach(word => {
            const tag = document.createElement('span');
            tag.className = 'keyword-tag';
            tag.textContent = word;
            keywordsList.appendChild(tag);
        });

        if (data.common_keywords.length === 0) {
            keywordsList.innerHTML = '<p style="color: #94a3b8; font-size: 0.85rem;">No common keywords found.</p>';
        }

        if (data.skills.length === 0) {
            skillsList.innerHTML = '<p style="color: #94a3b8; font-size: 0.85rem;">No specific skills detected.</p>';
        }

        // Show results
        resultsSection.classList.remove('hidden');
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }
});

function resetForm() {
    document.getElementById('upload-form').reset();
    document.getElementById('file-name').textContent = '';
    document.getElementById('results').classList.add('hidden');
    window.scrollTo({ top: 0, behavior: 'smooth' });
}
