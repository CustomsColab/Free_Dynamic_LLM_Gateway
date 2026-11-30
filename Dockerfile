# For Hugging Face Spaces (Docker SDK), Render, Railway or a school lab server.
FROM node:20-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-pip ffmpeg chromium fonts-noto-core \
        libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libgbm1 libasound2 \
        libpango-1.0-0 libcairo2 libxkbcommon0 libxcomposite1 libxdamage1 libxrandr2 \
    && rm -rf /var/lib/apt/lists/*

ENV REMOTION_BROWSER_EXECUTABLE=/usr/bin/chromium
WORKDIR /app

COPY package.json ./
RUN npm install --no-audit --no-fund

COPY requirements.txt ./
RUN pip3 install --no-cache-dir --break-system-packages -r requirements.txt

COPY . .
RUN mkdir -p jobs && chmod -R 777 /app

EXPOSE 7860
CMD ["streamlit", "run", "app.py", "--server.port=7860", "--server.address=0.0.0.0"]
