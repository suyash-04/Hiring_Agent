# Hiring AI - Smart Recruitment Dashboard

Hiring AI is an end-to-end technical recruitment automation platform that leverages Generative AI to streamline the hiring process from job description generation to interview scheduling.

## 🚀 Features

- **AI Job Architect**: Generates structured job descriptions from raw technical requirements.
- **Social Integration**: One-click posting to Facebook pages.
- **Automated Screening**: Uses AI to evaluate candidate resumes against specific job criteria.
- **Interview Orchestration**: Automatically schedules interviews and manages meeting logistics.
- **Historical Pipeline**: Track and manage multiple recruitment campaigns in one dashboard.

## 🛠️ Tech Stack

- **Frontend**: React (Vite), Tailwind CSS, Lucide Icons.
- **Backend**: FastAPI (Python), LangChain, Google Gemini AI.
- **Database**: SQLite.

## 📋 Prerequisites

- Node.js (v18+)
- Python (v3.9+)
- Google Gemini API Key
- Facebook Page ID and Token (for social posting)

## ⚙️ Setup

### Backend

1. Navigate to the project root.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a `.env` file from the example:
   ```bash
   cp .env.example .env
   ```
4. Configure your API keys in `.env`.
5. Start the API server:
   ```bash
   python -m app.backend.main
   ```

### Frontend

1. Navigate to `react_frontend`.
2. Install dependencies:
   ```bash
   npm install
   ```
3. Start the development server:
   ```bash
   npm run dev
   ```

## 🏗️ Project Structure

- `app/backend/`: FastAPI application and routers.
- `react_frontend/src/`: React application components and state logic.
- `src/pipeline/`: Core AI orchestration logic.
- `src/prompts/`: AI prompt templates for different stages.
- `src/utility/`: Helper functions for JD, resumes, and forms.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
