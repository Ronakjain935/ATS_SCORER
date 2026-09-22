"""
Job Matcher and Skill Gap Recommendation Engine.
Analyzes extracted candidate skills against industry standard job roles,
identifies remaining skills (skill gaps), and produces role-tailored resume blueprints.
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple

JOB_ROLES_CATALOG: List[Dict[str, Any]] = [
    {
        "role_id": "backend_engineer",
        "title": "Backend Software Engineer",
        "category": "Software Engineering",
        "description": "Designs, builds, and scales server-side architectures, REST/GraphQL APIs, distributed systems, and database pipelines.",
        "core_skills": [
            "python", "fastapi", "flask", "django", "sql", "postgresql",
            "rest api", "microservices", "docker", "git", "redis"
        ],
        "secondary_skills": [
            "kubernetes", "aws", "celery", "kafka", "graphql",
            "ci/cd", "system design", "pytest", "nosql", "mongodb"
        ],
        "typical_tools": ["Postman", "Docker", "Git", "GitHub Actions", "Redis", "Linux"],
        "salary_range": "$110,000 – $155,000 / ₹12 – 26 LPA",
        "market_demand": "Very High",
        "tailored_summary_template": (
            "Results-driven Backend Software Engineer with a solid foundation in {matched_skills_summary}. "
            "Skilled in designing high-throughput REST APIs, optimizing asynchronous microservices, and implementing resilient "
            "database caching architectures with Redis and PostgreSQL. Proven commitment to code quality, CI/CD automation, and scalable system design."
        ),
        "suggested_bullets": [
            "Architected and deployed high-performance asynchronous REST microservices using FastAPI and Docker, maintaining 99.9% uptime.",
            "Optimized relational database queries and integrated Redis caching, achieving a 40% reduction in average API response latency.",
            "Engineered automated CI/CD deployment workflows and containerized services, streamlining production releases."
        ]
    },
    {
        "role_id": "fullstack_engineer",
        "title": "Full Stack Software Engineer",
        "category": "Software Engineering",
        "description": "Bridges frontend user experiences with robust backend microservices, managing end-to-end web applications.",
        "core_skills": [
            "javascript", "typescript", "react", "python", "node.js",
            "html5", "css3", "sql", "rest api", "git"
        ],
        "secondary_skills": [
            "next.js", "docker", "tailwind css", "postgresql", "fastapi",
            "redux", "graphql", "aws", "jest", "ci/cd"
        ],
        "typical_tools": ["VS Code", "Node.js", "Docker", "Git", "Vite", "Postman"],
        "salary_range": "$115,000 – $165,000 / ₹14 – 30 LPA",
        "market_demand": "Extreme",
        "tailored_summary_template": (
            "Versatile Full Stack Software Engineer proficient in {matched_skills_summary}. "
            "Experienced in crafting responsive, user-centric frontend interfaces with React/TypeScript and developing scalable backend API services. "
            "Adept at agile workflows, full-stack state management, and seamless cloud integration."
        ),
        "suggested_bullets": [
            "Developed responsive single-page web applications utilizing React and TypeScript, improving user engagement and accessibility by 35%.",
            "Implemented end-to-end RESTful APIs with secure authentication and database persistence, serving cross-platform clients.",
            "Collaborated across agile sprints to translate design mockups into production-ready full-stack features."
        ]
    },
    {
        "role_id": "ml_engineer",
        "title": "AI & Machine Learning Engineer",
        "category": "Artificial Intelligence",
        "description": "Constructs, fine-tunes, and deploys machine learning models, NLP pipelines, and LLM-powered applications into production.",
        "core_skills": [
            "python", "machine learning", "deep learning", "pytorch", "tensorflow",
            "scikit-learn", "nlp", "numpy", "pandas", "spacy"
        ],
        "secondary_skills": [
            "transformers", "huggingface", "llm", "langchain", "groq",
            "fastapi", "docker", "mlops", "sentence-transformers", "vector database"
        ],
        "typical_tools": ["Jupyter", "PyTorch", "Hugging Face", "FastAPI", "Docker", "W&B"],
        "salary_range": "$125,000 – $180,000 / ₹16 – 35 LPA",
        "market_demand": "Extreme",
        "tailored_summary_template": (
            "Innovative AI & Machine Learning Engineer specializing in {matched_skills_summary}. "
            "Demonstrated expertise in building scalable NLP pipelines, fine-tuning modern transformer models, and deploying ML inference APIs. "
            "Strong command of vector embeddings, neural architectures, and data-driven evaluation metrics."
        ),
        "suggested_bullets": [
            "Trained and evaluated transformer-based NLP and semantic similarity models, delivering measurable increases in precision and recall.",
            "Packaged and served ML inference models via containerized FastAPI endpoints, ensuring sub-100ms response latencies.",
            "Integrated large language model APIs and prompt engineering chains with robust fallback mechanisms."
        ]
    },
    {
        "role_id": "data_scientist",
        "title": "Data Scientist & Analytics Specialist",
        "category": "Data & Analytics",
        "description": "Transforms complex structured and unstructured datasets into statistical models, predictive analytics, and executive business insights.",
        "core_skills": [
            "python", "sql", "pandas", "numpy", "scikit-learn",
            "data visualization", "statistics", "matplotlib", "seaborn"
        ],
        "secondary_skills": [
            "tableau", "power bi", "machine learning", "a/b testing",
            "bigquery", "data modeling", "hypothesis testing", "r"
        ],
        "typical_tools": ["JupyterLab", "Tableau", "SQL Workbench", "Pandas", "Scikit-Learn"],
        "salary_range": "$105,000 – $150,000 / ₹11 – 24 LPA",
        "market_demand": "High",
        "tailored_summary_template": (
            "Analytical Data Scientist skilled in {matched_skills_summary}. "
            "Proven track record of formulating predictive models, executing rigorous statistical A/B testing, and extracting actionable business intelligence from large-scale datasets."
        ),
        "suggested_bullets": [
            "Developed predictive statistical models in Python and Scikit-Learn, yielding actionable forecasts that drove key business decisions.",
            "Engineered automated ETL pipelines and SQL queries aggregating disparate customer records into normalized analytics schemas.",
            "Created interactive visualization dashboards in Matplotlib/Seaborn to communicate complex quantitative insights to stakeholders."
        ]
    },
    {
        "role_id": "devops_cloud_engineer",
        "title": "DevOps & Cloud Infrastructure Engineer",
        "category": "Cloud & Infrastructure",
        "description": "Automates cloud deployments, infrastructure as code (IaC), continuous integration/deployment, and site reliability.",
        "core_skills": [
            "linux", "docker", "kubernetes", "aws", "ci/cd",
            "git", "python", "bash", "terraform"
        ],
        "secondary_skills": [
            "ansible", "prometheus", "grafana", "nginx", "azure",
            "gcp", "helm", "security", "microservices"
        ],
        "typical_tools": ["Docker", "Kubernetes", "AWS Console", "Terraform", "GitHub Actions"],
        "salary_range": "$120,000 – $170,000 / ₹14 – 32 LPA",
        "market_demand": "Very High",
        "tailored_summary_template": (
            "Cloud & DevOps Engineer with hands-on proficiency in {matched_skills_summary}. "
            "Specialized in automated CI/CD pipeline development, container orchestration with Docker and Kubernetes, and infrastructure as code on AWS."
        ),
        "suggested_bullets": [
            "Automated multi-stage CI/CD pipelines with GitHub Actions and Docker, accelerating release velocity by 60%.",
            "Managed containerized workloads across Kubernetes clusters with automated health probes and horizontal autoscaling.",
            "Provisioned resilient cloud infrastructure adhering to strict security and zero-downtime deployment practices."
        ]
    },
    {
        "role_id": "frontend_engineer",
        "title": "Frontend Software Engineer",
        "category": "Software Engineering",
        "description": "Crafts accessible, high-performance web applications, responsive user interfaces, and modular UI components.",
        "core_skills": [
            "javascript", "typescript", "react", "html5", "css3",
            "responsive design", "git", "rest api"
        ],
        "secondary_skills": [
            "next.js", "tailwind css", "redux", "jest", "vite",
            "webpack", "accessibility (a11y)", "ui/ux design", "figma"
        ],
        "typical_tools": ["React", "TypeScript", "Tailwind", "Vite", "Figma", "Chrome DevTools"],
        "salary_range": "$100,000 – $145,000 / ₹10 – 22 LPA",
        "market_demand": "High",
        "tailored_summary_template": (
            "Creative Frontend Engineer with strong expertise in {matched_skills_summary}. "
            "Dedicated to delivering pixel-perfect, accessible, and fast web applications using React, modern CSS systems, and modular TypeScript."
        ),
        "suggested_bullets": [
            "Architected responsive, accessible UI component libraries in React and TypeScript, standardizing design patterns across modules.",
            "Optimized core web vitals and frontend bundle sizes, slashing page load times by 40%.",
            "Connected complex REST/GraphQL APIs with robust client-side state caching and error handling."
        ]
    },
    {
        "role_id": "data_engineer",
        "title": "Data Engineer",
        "category": "Data & Analytics",
        "description": "Architects robust data lakes, streaming ETL pipelines, distributed data storage, and analytical warehousing.",
        "core_skills": [
            "python", "sql", "spark", "hadoop", "etl",
            "postgresql", "airflow", "git"
        ],
        "secondary_skills": [
            "kafka", "docker", "aws", "snowflake", "bigquery",
            "nosql", "redis", "dbt", "databricks"
        ],
        "typical_tools": ["Apache Spark", "Airflow", "PostgreSQL", "Docker", "Snowflake"],
        "salary_range": "$118,000 – $168,000 / ₹13 – 28 LPA",
        "market_demand": "Very High",
        "tailored_summary_template": (
            "Data Engineer with deep competence in {matched_skills_summary}. "
            "Experienced in engineering high-throughput batch and streaming data pipelines, database modeling, and scalable cloud data warehouses."
        ),
        "suggested_bullets": [
            "Designed and scheduled reliable ETL pipelines processing gigabytes of raw event records using Python and SQL.",
            "Structured relational and NoSQL databases for optimal query performance, partitioning, and automated backup.",
            "Implemented data validation monitors ensuring 99.8% pipeline data integrity and schema conformity."
        ]
    },
    {
        "role_id": "qa_automation_engineer",
        "title": "QA Automation & SDET Engineer",
        "category": "Quality Engineering",
        "description": "Designs automated test frameworks, regression suites, API test harnesses, and quality gate pipelines.",
        "core_skills": [
            "python", "selenium", "pytest", "git", "rest api",
            "test automation", "sql"
        ],
        "secondary_skills": [
            "playwright", "cypress", "postman", "docker", "ci/cd",
            "performance testing", "jmeter", "jenkins"
        ],
        "typical_tools": ["pytest", "Selenium", "Postman", "GitHub Actions", "Docker"],
        "salary_range": "$95,000 – $138,000 / ₹9 – 20 LPA",
        "market_demand": "High",
        "tailored_summary_template": (
            "Quality-focused SDET with expertise in {matched_skills_summary}. "
            "Adept at building robust end-to-end automation frameworks, executing API integration tests, and integrating quality gates into CI/CD workflows."
        ),
        "suggested_bullets": [
            "Developed scalable automated test suites using pytest and Selenium, expanding regression coverage from 45% to 92%.",
            "Integrated automated test execution into CI/CD pipelines, catching critical regression defects before production deployment.",
            "Authored comprehensive API test scripts verifying payload validation, authentication, and HTTP status handling."
        ]
    }
]

INDUSTRY_BENCHMARK_SKILLS = {
    "Core Languages": ["python", "javascript", "typescript", "sql", "java", "c++", "go", "bash"],
    "Frameworks & Libraries": ["fastapi", "react", "django", "flask", "node.js", "next.js", "pytorch", "scikit-learn", "streamlit"],
    "Cloud & Infrastructure": ["docker", "kubernetes", "aws", "ci/cd", "linux", "git", "terraform", "redis", "postgresql"],
    "Engineering Practices": ["rest api", "microservices", "system design", "unit testing", "agile", "data structures", "algorithms"]
}


def _normalize_skill(s: str) -> str:
    """Normalize a skill string for fuzzy matching."""
    s = s.lower().strip()
    s = re.sub(r'[\(\)\[\]\{\}\.\,\;]', '', s)
    s = re.sub(r'\s+', ' ', s)
    return s


def _skill_matches(candidate_skill: str, target_skill: str) -> bool:
    """Check if candidate skill matches target skill taking aliases into account."""
    c = _normalize_skill(candidate_skill)
    t = _normalize_skill(target_skill)

    if c == t:
        return True

    aliases = {
        "python": ["python3", "py"],
        "javascript": ["js", "ecmascript"],
        "typescript": ["ts"],
        "react": ["reactjs", "react.js"],
        "node.js": ["nodejs", "node"],
        "fastapi": ["fast-api"],
        "postgresql": ["postgres", "pgsql"],
        "docker": ["containerization", "containers"],
        "kubernetes": ["k8s"],
        "machine learning": ["ml"],
        "deep learning": ["dl"],
        "rest api": ["restful", "restful api", "rest apis", "rest"],
        "git": ["github", "gitlab"],
        "ci/cd": ["cicd", "continuous integration", "github actions"],
        "aws": ["amazon web services", "aws s3", "aws ec2"],
        "nlp": ["natural language processing"],
        "sql": ["mysql", "postgresql", "sqlite", "tsql"],
        "scikit-learn": ["sklearn"],
    }

    # Direct substring or alias match
    if t in c or c in t:
        return True

    for canonical, syns in aliases.items():
        if (t == canonical or t in syns) and (c == canonical or c in syns):
            return True

    return False


def match_candidate_to_jobs(candidate_skills: List[str]) -> List[Dict[str, Any]]:
    """
    Evaluates candidate skills against all standard job roles in the catalog.
    Returns ranked job recommendations with match percentages, matched skills,
    and remaining skills (skills gap) needed for 100% readiness.
    """
    if not candidate_skills:
        candidate_skills = []

    norm_candidate = [_normalize_skill(s) for s in candidate_skills if s]

    recommendations = []

    for role in JOB_ROLES_CATALOG:
        core = role["core_skills"]
        secondary = role["secondary_skills"]

        matched_core = []
        missing_core = []
        for cs in core:
            if any(_skill_matches(cand, cs) for cand in norm_candidate):
                matched_core.append(cs)
            else:
                missing_core.append(cs)

        matched_sec = []
        missing_sec = []
        for ss in secondary:
            if any(_skill_matches(cand, ss) for cand in norm_candidate):
                matched_sec.append(ss)
            else:
                missing_sec.append(ss)

        # Core skills weighted 70%, secondary skills weighted 30%
        core_ratio = len(matched_core) / max(len(core), 1)
        sec_ratio = len(matched_sec) / max(len(secondary), 1)
        match_pct = round((core_ratio * 70.0 + sec_ratio * 30.0), 1)

        # Boost if strong overlap
        match_score = min(100.0, max(0.0, match_pct))

        matched_all = [s.title() for s in (matched_core + matched_sec)]
        remaining_all = [s.title() for s in (missing_core + missing_sec)]

        # Generate custom summary for tailoring
        matched_str = ", ".join(matched_all[:4]) if matched_all else "modern development practices"
        tailored_summary = role["tailored_summary_template"].format(matched_skills_summary=matched_str)

        recommendations.append({
            "role_id": role["role_id"],
            "title": role["title"],
            "category": role["category"],
            "description": role["description"],
            "match_percentage": match_score,
            "matched_skills": matched_all,
            "missing_skills": remaining_all,
            "missing_core_skills": [s.title() for s in missing_core],
            "missing_secondary_skills": [s.title() for s in missing_sec],
            "salary_range": role["salary_range"],
            "market_demand": role["market_demand"],
            "typical_tools": role["typical_tools"],
            "tailored_summary": tailored_summary,
            "suggested_bullets": role["suggested_bullets"],
        })

    # Sort descending by match percentage
    recommendations.sort(key=lambda r: r["match_percentage"], reverse=True)
    return recommendations


def analyze_candidate_skill_gap(candidate_skills: List[str]) -> Dict[str, Any]:
    """
    Computes an overarching Skill Gap Analysis:
    - What skills the resume has.
    - What critical skills are remaining/missing across industry benchmarks.
    - Categorized breakdown with recommendations.
    """
    norm_candidate = [_normalize_skill(s) for s in (candidate_skills or [])]

    categories_breakdown = {}
    total_benchmark_skills = 0
    total_possessed_skills = 0
    all_missing_skills = []

    for category, benchmark_list in INDUSTRY_BENCHMARK_SKILLS.items():
        possessed = []
        missing = []
        for item in benchmark_list:
            total_benchmark_skills += 1
            if any(_skill_matches(cand, item) for cand in norm_candidate):
                possessed.append(item.title())
                total_possessed_skills += 1
            else:
                missing.append(item.title())
                all_missing_skills.append(item.title())

        coverage = round((len(possessed) / max(len(benchmark_list), 1)) * 100, 1)
        categories_breakdown[category] = {
            "possessed": possessed,
            "missing": missing,
            "coverage_pct": coverage
        }

    overall_readiness = round((total_possessed_skills / max(total_benchmark_skills, 1)) * 100, 1)

    # Top recommended skills to learn immediately
    high_priority_to_learn = [s for s in all_missing_skills if s.lower() in [
        "docker", "fastapi", "rest api", "ci/cd", "postgresql", "typescript", "react", "system design"
    ]][:5]

    return {
        "overall_readiness_pct": overall_readiness,
        "possessed_count": total_possessed_skills,
        "remaining_count": len(all_missing_skills),
        "categories": categories_breakdown,
        "high_priority_to_learn": high_priority_to_learn,
        "candidate_skills": [s.title() for s in candidate_skills]
    }
