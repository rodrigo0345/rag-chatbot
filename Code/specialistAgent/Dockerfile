FROM python:3.13-slim

WORKDIR /app

# Copy requirements file first for better caching
COPY ./Code/specialistAgent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code and env file
RUN mkdir -p /app/Code/specialistAgent
COPY ./Code/specialistAgent/ /app/Code/specialistAgent/

# Set Python and Flask environment variables
ENV PYTHONUNBUFFERED=1
ENV FLASK_DEBUG=0

# Expose the port (this will now be handled by Flask dynamically)
EXPOSE 3001

# Fix the path to point to app.py in the src directory
CMD ["python", "-m", "Code.specialistAgent.src.app"]