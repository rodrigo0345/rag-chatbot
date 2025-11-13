FROM python:3.13-slim

ENV HF_HOME=/cache

# Fallback
ARG EMBEDDING_MODEL="all-MiniLM-L6-v2"
ENV EMBEDDING_MODEL=${EMBEDDING_MODEL}

WORKDIR /app

# Copy requirements file first for better caching
COPY ./Code/specialistAgent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download embedding model
COPY ./Code/specialistAgent/download_model.py .
RUN echo "--- A construir imagem: A descarregar o modelo definido por EMBEDDING_MODEL: ${EMBEDDING_MODEL} ---"
RUN python download_model.py

# Copy source code and env file
RUN mkdir -p /app/Code/specialistAgent
COPY ./Code/specialistAgent/ /app/Code/specialistAgent/

RUN mkdir -p /app/Code/agentUtils
COPY ./Code/agentUtils/ /app/Code/agentUtils/

# Set Python and Flask environment variables
ENV PYTHONUNBUFFERED=1
ENV FLASK_DEBUG=0

# Expose the port (this will now be handled by Flask dynamically)
EXPOSE 3000

# Fix the path to point to app.py in the src directory
CMD ["python", "-m", "Code.specialistAgent.src.app"]