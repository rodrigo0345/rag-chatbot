FROM python:3.13-slim

# Set working directory in container
WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Copy requirements file
COPY Code/OrchestratorService/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
RUN mkdir -p /app/Code/OrchestratorService
COPY Code/OrchestratorService/* /app/Code/OrchestratorService/

# Expose port
EXPOSE 5001

# Command to run the application
CMD ["python", "-m", "Code.OrchestratorService.main"]
