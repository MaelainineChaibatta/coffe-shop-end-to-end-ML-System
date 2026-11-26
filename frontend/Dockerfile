# ---- Stage1: build react app
FROM node:22-alpine AS frontend-builder

# ---- Work inside /app
WORKDIR /app

# ---- Copy package files
COPY package.json package-lock.json ./

# ---- Install the exact dependency versions
RUN npm ci

# ---- Copy the frontend source and configuration files
COPY . .

# ----build the production version of react
# the generated files will be stored in /app/dist
RUN npm run build

# ---- Stage2: serving react using NGINX
FROM nginx:alpine AS production 

# ---- Remove the default nginx website config
RUN rm /etc/nginx/conf.d/default.conf

# ---- Add our dashboard and api proxy config 
COPY nginx.conf /etc/nginx/conf.d/default.conf 

# ---- Copy only the compiled react files from first stage
COPY --from=frontend-builder /app/dist /usr/share/nginx/html

# ---- nginx listens on port 80
EXPOSE 80

# Check that the dashboard web server is responding.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget --quiet --spider http://127.0.0.1/health || exit 1

# Start nginx 
CMD ["nginx" ,"-g" ,"daemon off;"]




















