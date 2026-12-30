# 🤖 Flask Cohere Chatbot

A simple conversational web app built with Python and Flask, powered by Cohere's AI language model. Type any prompt and get an AI-generated response instantly.

\---

## Features

* Natural language responses powered by Cohere's `command-a-03-2025` model
* Clean, minimal web interface
* CSRF-protected form handling via Flask-WTF
* Easy to extend and customize

\---

## Tech Stack

* **Backend:** Python, Flask
* **AI:** Cohere Chat API
* **Frontend:** HTML, CSS
* **Forms:** Flask-WTF, WTForms

\---

## Getting Started

### Prerequisites

* Python 3.8+
* A [Cohere API key](https://dashboard.cohere.com/api-keys)

### Installation

1. **Clone the repository**

```bash
   git clone https://github.com/your-username/flask-cohere-chatbot.git
   cd flask-cohere-chatbot
   ```

2. **Create and activate a virtual environment**

```bash
   python -m venv venv
   venv\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\Scripts\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\activate      # Windows
   source venv/bin/activate   # Mac/Linux
   ```

3. **Install dependencies**

```bash
   pip install flask flask-wtf cohere python-dotenv
   ```

4. **Set up your API key**

   Create a `.env` file in the project root:

   ```
   COHERE\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\_API\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\\_KEY=your-api-key-here
   ```

5. **Run the app**

   ```bash
   flask run
   ```

6. Open your browser and go to `http://127.0.0.1:5000`

   \---

   ## Project Structure

   ```
flask-cohere-chatbot/

   flask-cohere-chatbot/

   flask-cohere-chatbot/

   flask-cohere-chatbot/

   flask-cohere-chatbot/
├── app.py
├── .env               # API key (do not commit)
├── .gitignore
└── templates/
└── home.html

   ```

   \\\\\\\\\\\\\\\\---

   ## Security Note

   Never commit your `.env` file or hardcode your API key in source code. Add `.env` to your `.gitignore`:

   ```

   venv/
.env
\_\_pycache\_\_/

   ```

   \\\\\\\\\\\\\\\\---

   ## License

   MIT





