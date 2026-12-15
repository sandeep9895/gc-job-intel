FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY features.py train.py serve.py ./
# Default = serve predictions. The training job overrides this with: python train.py
CMD exec gunicorn --bind 0.0.0.0:${AIP_HTTP_PORT:-8080} --workers 1 --timeout 120 serve:app
