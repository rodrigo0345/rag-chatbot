FROM python:3.13-slim

# Set working directory in container
WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Copy requirements file
COPY ./Code/globalAgent/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
RUN mkdir -p /app/Code/globalAgent
COPY ./Code/globalAgent/ /app/Code/globalAgent/

RUN mkdir -p /app/Code/agentUtils
COPY ./Code/agentUtils/ /app/Code/agentUtils/

# Expose port
EXPOSE 5001

# Command to run the application
CMD ["python", "-m", "Code.globalAgent.main"]
