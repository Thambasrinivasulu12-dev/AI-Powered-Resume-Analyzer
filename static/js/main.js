document.addEventListener("DOMContentLoaded", function () {
  // Drag-and-drop file upload zone support
  document.querySelectorAll("[data-dropzone]").forEach(function (zone) {
    const inputId = zone.getAttribute("data-input-id");
    const fileInput = inputId ? document.getElementById(inputId) : zone.querySelector("input[type='file']");
    const labelEl = zone.querySelector("[data-file-label]");

    if (!fileInput) return;

    function updateLabel(files) {
      if (!labelEl) return;
      if (files && files.length > 0) {
        const file = files[0];
        const sizeKb = (file.size / 1024).toFixed(1);
        labelEl.innerHTML =
          '<i class="bi bi-file-earmark-check text-success me-1"></i>' +
          '<strong>' + file.name.replace(/</g, "&lt;").replace(/>/g, "&gt;") + "</strong>" +
          ' <span class="text-muted">(' + sizeKb + " KB)</span>";
      } else {
        labelEl.textContent = "PDF or DOCX up to 5 MB";
      }
    }

    zone.addEventListener("click", function (event) {
      if (event.target !== fileInput) {
        fileInput.click();
      }
    });

    fileInput.addEventListener("change", function () {
      updateLabel(fileInput.files);
    });

    ["dragenter", "dragover"].forEach(function (evtName) {
      zone.addEventListener(evtName, function (event) {
        event.preventDefault();
        event.stopPropagation();
        zone.classList.add("drag-over");
      });
    });

    ["dragleave", "drop"].forEach(function (evtName) {
      zone.addEventListener(evtName, function (event) {
        event.preventDefault();
        event.stopPropagation();
        zone.classList.remove("drag-over");
      });
    });

    zone.addEventListener("drop", function (event) {
      const files = event.dataTransfer.files;
      if (files && files.length > 0) {
        fileInput.files = files;
        updateLabel(files);
      }
    });
  });

  // Button spinner feedback on form submit
  document.querySelectorAll("form[data-loading-form]").forEach(function (form) {
    form.addEventListener("submit", function () {
      const btn = form.querySelector("button[type='submit']");
      if (btn && !btn.disabled) {
        btn.disabled = true;
        const loadingText = btn.getAttribute("data-loading-text") || "Processing...";
        btn.innerHTML =
          '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>' +
          loadingText;
      }
    });
  });

  // Quick-fill sample job descriptions on the Analyze page (for easy testing)
  const sampleJDs = {
    backend: {
      title: "Python Django Backend Developer",
      company: "CloudCore Systems",
      text:
        "We are seeking a Python Django Backend Developer with 2+ years of experience building scalable REST APIs and database-backed web applications.\n\n" +
        "Required Skills & Qualifications:\n" +
        "- Strong proficiency in Python, Django, Django REST Framework, and SQL.\n" +
        "- Hands-on experience designing schemas and optimizing queries in MySQL or PostgreSQL.\n" +
        "- Experience with REST API design, JWT authentication, Git, Docker, and Linux environments.\n" +
        "- Familiarity with Redis caching, Celery background tasks, and automated unit testing with Pytest.\n" +
        "- Exposure to AWS (EC2, S3, RDS) and CI/CD pipelines using GitHub Actions.\n" +
        "- Strong problem solving, teamwork, and communication skills in an Agile/Scrum environment."
    },
    datascience: {
      title: "Junior Data Scientist / NLP Engineer",
      company: "InsightPulse Analytics",
      text:
        "Join our analytics team as a Junior Data Scientist / NLP Engineer (1-3 years of experience).\n\n" +
        "Responsibilities & Requirements:\n" +
        "- Build NLP pipelines and text classification models using Python, NLTK, spaCy, and scikit-learn.\n" +
        "- Perform exploratory data analysis, feature engineering, and statistical analysis with Pandas and NumPy.\n" +
        "- Extract insights from relational databases using SQL (PostgreSQL or MySQL).\n" +
        "- Create dashboards and visual reports using Matplotlib, Seaborn, Plotly, or Power BI.\n" +
        "- Deploy ML APIs with FastAPI or Flask, Docker, and Git version control.\n" +
        "- Familiarity with TF-IDF, PyTorch or TensorFlow, and AWS is a strong plus."
    }
  };

  document.querySelectorAll("[data-sample-jd]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const key = btn.getAttribute("data-sample-jd");
      const sample = sampleJDs[key];
      if (!sample) return;
      const titleInput = document.getElementById("id_job_title");
      const companyInput = document.getElementById("id_company");
      const jdInput = document.getElementById("id_job_description");
      if (titleInput) titleInput.value = sample.title;
      if (companyInput) companyInput.value = sample.company;
      if (jdInput) jdInput.value = sample.text;
    });
  });
});
