# Hugging Face Space: builds Basira straight from the GitHub repository.
# After pushing new code to GitHub, use "Factory rebuild" in the Space settings.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user

RUN git clone --depth 1 https://github.com/shaimaa204/basira.git app
WORKDIR /home/user/app
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m basira.data.bootstrap

# Each visitor gets a few questions, so the shared free model quota lasts
ENV BASIRA_MAX_QUESTIONS=15
EXPOSE 8501
CMD ["python", "-m", "streamlit", "run", "app/streamlit_app.py", "--server.port=8501", "--server.address=0.0.0.0"]
