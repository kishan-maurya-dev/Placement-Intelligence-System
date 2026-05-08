const manualForm = document.querySelector('#manualForm');
const resumeForm = document.querySelector('#resumeForm');
const manualPanel = document.querySelector('#manualPanel');
const resumePanel = document.querySelector('#resumePanel');
const emptyState = document.querySelector('#emptyState');
const resultState = document.querySelector('#resultState');
const manualSampleBtn = document.querySelector('#manualSampleBtn');
const resumeSampleBtn = document.querySelector('#resumeSampleBtn');
const dropZone = document.querySelector('#dropZone');
const resumeFile = document.querySelector('#resumeFile');
const fileName = document.querySelector('#fileName');

const themeToggle = document.querySelector('#themeToggle');
const themeText = document.querySelector('#themeText');

initTheme();

themeToggle.addEventListener('click', () => {
    const nextTheme = document.body.classList.contains('dark-mode') ? 'light' : 'dark';
    applyTheme(nextTheme);
    localStorage.setItem('placementTheme', nextTheme);
});

function initTheme() {
    const savedTheme = localStorage.getItem('placementTheme') || 'light';
    applyTheme(savedTheme);
}

function applyTheme(theme) {
    const isDark = theme === 'dark';
    document.body.classList.toggle('dark-mode', isDark);
    themeToggle.setAttribute('aria-pressed', String(isDark));
    themeToggle.setAttribute('aria-label', isDark ? 'Switch to light mode' : 'Switch to dark mode');
    themeText.textContent = isDark ? 'Dark Mode' : 'Light Mode';
}

const scoreLimits = {
    CGPA: 25,
    Skills: 30,
    Projects: 20,
    Internships: 15,
    Certifications: 10,
};

document.querySelectorAll('.mode-card').forEach((card) => {
    card.addEventListener('click', () => switchMode(card.dataset.mode));
});

document.querySelectorAll('input[type="range"]').forEach((slider) => {
    const output = document.querySelector(`#${slider.dataset.output}`);

    slider.addEventListener('input', () => {
        output.textContent = slider.value;
    });
});

manualSampleBtn.addEventListener('click', () => {
    manualForm.manual_cgpa.value = 8.4;
    manualForm.manual_aptitude_score.value = 88;
    manualForm.manual_soft_skills_rating.value = 4.4;
    manualForm.manual_ssc_marks.value = 82;
    manualForm.manual_hsc_marks.value = 84;
    manualForm.manual_internships.value = 1;
    manualForm.manual_projects.value = 3;
    manualForm.manual_certifications.value = 4;
    manualForm.manual_extracurricular_activities.value = 'Yes';
    manualForm.manual_placement_training.value = 'Yes';
    manualForm.manual_skills.value = 'Python, SQL, Machine Learning, Flask, Git, Data Analysis';
    syncRangeOutputs();
});

if (resumeSampleBtn) {
    resumeSampleBtn.addEventListener('click', () => {
        alert('In resume mode, upload a PDF, DOCX, DOC, RTF, TXT, PNG, or JPG file. Scanned files need OCR tools installed.');
    });
}

manualForm.addEventListener('submit', (event) => submitForm(event, manualForm));
resumeForm.addEventListener('submit', (event) => submitForm(event, resumeForm));

resumeFile.addEventListener('change', () => {
    fileName.textContent = resumeFile.files.length ? resumeFile.files[0].name : 'Drag file here or click to browse';
});

dropZone.addEventListener('dragover', (event) => {
    event.preventDefault();
    dropZone.classList.add('dragging');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragging');
});

dropZone.addEventListener('drop', (event) => {
    event.preventDefault();
    dropZone.classList.remove('dragging');

    if (event.dataTransfer.files.length > 0) {
        resumeFile.files = event.dataTransfer.files;
        fileName.textContent = event.dataTransfer.files[0].name;
    }
});

function switchMode(mode) {
    document.querySelectorAll('.mode-card').forEach((card) => {
        card.classList.toggle('active', card.dataset.mode === mode);
    });

    manualPanel.classList.toggle('active-form', mode === 'manual');
    resumePanel.classList.toggle('active-form', mode === 'resume');
}

function syncRangeOutputs() {
    document.querySelectorAll('input[type="range"]').forEach((slider) => {
        const output = document.querySelector(`#${slider.dataset.output}`);
        output.textContent = slider.value;
    });
}

async function submitForm(event, form) {
    event.preventDefault();

    const button = form.querySelector('.primary-button');
    button.classList.add('loading');
    button.textContent = 'Analyzing...';

    const formData = new FormData(form);

    try {
        const response = await fetch('/api/analyze', {
            method: 'POST',
            body: formData,
        });

        const data = await response.json();
        renderDashboard(data);
    } catch (error) {
        alert('Something went wrong while analyzing the profile.');
    } finally {
        button.classList.remove('loading');
        button.textContent = form.dataset.mode === 'manual' ? 'Analyze Manual Profile' : 'Analyze Uploaded Resume';
    }
}

function renderDashboard(data) {
    emptyState.classList.add('hidden');
    resultState.classList.remove('hidden');

    const probability = data.prediction.probability;
    const probabilityPercent = probability === null ? null : Math.round(probability * 100);

    document.querySelector('#predictionText').textContent = data.prediction.prediction;
    document.querySelector('#probabilityText').textContent = probabilityPercent === null ? 'N/A' : `${probabilityPercent}%`;
    document.querySelector('#scoreText').textContent = `${data.feedback.score}/100`;
    document.querySelector('#modeLabel').textContent = data.mode === 'manual' ? 'Manual Input Result' : 'Resume Upload Result';

    renderProbability(probabilityPercent, data.prediction.prediction);
    renderDetectedProfile(data.profile);
    renderProfileBars(data.charts.profile_counts);
    renderScoreBars(data.charts.score_breakdown);
    renderList('#strengthList', data.feedback.strengths);
    renderList('#weaknessList', data.feedback.weaknesses);
    renderList('#suggestionList', data.feedback.suggestions);
    renderGeminiSuggestions(data.feedback.ai);
    renderResume(data.resume, data.mode);

    resultState.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderProbability(percent, prediction) {
    const circle = document.querySelector('#probabilityCircle');
    const circleText = document.querySelector('#circleText');
    const title = document.querySelector('#probabilityTitle');
    const message = document.querySelector('#probabilityMessage');

    if (percent === null) {
        circle.style.background = 'conic-gradient(#94a3b8 0deg, #e2e8f0 0deg)';
        circleText.textContent = 'N/A';
        title.textContent = 'Model Not Available';
        message.textContent = 'Train the model first using python3 train_model.py.';
        return;
    }

    const degrees = Math.round((percent / 100) * 360);
    const color = percent >= 75 ? '#0f766e' : percent >= 50 ? '#d97706' : '#dc2626';

    circle.style.background = `conic-gradient(${color} ${degrees}deg, #e2e8f0 ${degrees}deg)`;
    circleText.textContent = `${percent}%`;
    title.textContent = `${prediction} Candidate`;

    if (percent >= 75) {
        message.textContent = 'Strong chance. Keep polishing projects, resume keywords, and interview answers.';
    } else if (percent >= 50) {
        message.textContent = 'less chance. Improve weak areas to raise your placement chance.';
    } else {
        message.textContent = 'Needs improvement. Focus on aptitude, projects, internships, and placement training.';
    }
}

function renderDetectedProfile(profile) {
    const container = document.querySelector('#detectedProfile');
    const rows = [
        ['CGPA', profile.cgpa],
        ['Internships', profile.internships],
        ['Projects', profile.projects_count],
        ['Certifications', profile.certifications],
        ['Aptitude', profile.aptitude_score],
        ['Soft Skills', profile.soft_skills_rating],
        ['SSC', profile.ssc_marks],
        ['HSC', profile.hsc_marks],
    ];

    container.innerHTML = '';

    rows.forEach(([label, value]) => {
        const item = document.createElement('div');
        item.className = 'detected-item';
        item.innerHTML = `<span>${label}</span><strong>${value}</strong>`;
        container.appendChild(item);
    });
}

function renderProfileBars(rows) {
    const container = document.querySelector('#profileBars');
    container.innerHTML = '';

    rows.forEach((row) => {
        const percent = Math.min((row.value / row.max) * 100, 100);
        container.appendChild(createBar(row.label, percent, `${row.value}/${row.max}`));
    });
}

function renderScoreBars(scoreBreakdown) {
    const container = document.querySelector('#scoreBars');
    container.innerHTML = '';

    Object.entries(scoreBreakdown).forEach(([label, value]) => {
        const max = scoreLimits[label] || 100;
        const percent = Math.min((value / max) * 100, 100);
        container.appendChild(createBar(label, percent, `${value}/${max}`));
    });
}

function createBar(label, percent, valueText) {
    const row = document.createElement('div');
    row.className = 'bar-row';

    row.innerHTML = `
        <strong>${label}</strong>
        <div class="bar-track"><div class="bar-fill" style="width: ${percent}%"></div></div>
        <span>${valueText}</span>
    `;

    return row;
}

function renderList(selector, items) {
    const list = document.querySelector(selector);
    list.innerHTML = '';

    items.forEach((item) => {
        const li = document.createElement('li');
        li.textContent = item;
        list.appendChild(li);
    });
}

function renderGeminiSuggestions(aiFeedback) {
    const status = document.querySelector('#aiStatus');
    const suggestions = aiFeedback?.suggestions || [];

    status.textContent = aiFeedback?.enabled ? 'Gemini' : 'Not Enabled';

    if (suggestions.length === 0) {
        renderList('#aiSuggestionList', [aiFeedback?.status || 'Set GEMINI_API_KEY to enable AI suggestions.']);
        return;
    }

    renderList('#aiSuggestionList', suggestions);
}

function renderResume(resume, mode) {
    const chips = document.querySelector('#skillChips');
    const status = document.querySelector('#resumeStatus');
    chips.innerHTML = '';

    if (mode === 'resume' && resume.extraction?.source === 'gemini') {
        status.textContent = 'AI Extracted';
    } else {
        status.textContent = mode === 'resume' ? (resume.error ? 'Needs Text CV' : (resume.uploaded ? 'Local Parser' : 'No File')) : 'Manual Mode';
    }

    if (resume.skills.length === 0) {
        chips.innerHTML = '<span class="chip">No skills detected yet</span>';
    } else {
        resume.skills.forEach((skill) => {
            const chip = document.createElement('span');
            chip.className = 'chip';
            chip.textContent = skill;
            chips.appendChild(chip);
        });
    }

    renderList('#projectList', resume.projects.length ? resume.projects : ['No project lines detected from resume.']);
    renderList('#educationList', resume.education.length ? resume.education : ['No education lines detected from resume.']);
    document.querySelector('#resumePreview').textContent = resume.error || resume.text_preview || 'Upload a resume to see extracted text preview.';
}
