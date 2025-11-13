FROM node:20-alpine

# Use the label you provided
LABEL authors="rodrigo0345"

# Set the working directory inside the container
WORKDIR /app

# Copy the package.json and package-lock.json (or yarn.lock) first
# This takes advantage of Docker's layer caching.
# 'npm install' will only re-run if these files change.
COPY Code/frontend/frontendservice/package*.json .

# Install project dependencies
RUN npm install

# Copy the rest of your project's source code
# This is technically optional if you always mount a volume,
# but it's good practice to have the code in the image.
COPY Code/frontend/frontendservice/* .

# Expose the port the Vue dev server runs on.
# Vite (default for new Vue 3) uses 5173.
# Vue CLI (older) often uses 8080.
# Change this to match your project!
EXPOSE 5173

# The command to start the development server.
# 'npm run dev' is common for Vite.
# 'npm run serve' is common for Vue CLI.
# Change this to match your package.json!
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]