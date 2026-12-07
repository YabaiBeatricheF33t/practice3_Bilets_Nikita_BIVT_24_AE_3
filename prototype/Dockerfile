FROM python:3.11-slim
RUN pip install --no-cache-dir pandas numpy scikit-learn matplotlib
WORKDIR /app
COPY forecast.py calc.py /app/
CMD ["sh", "-c", "python forecast.py && python calc.py"]
