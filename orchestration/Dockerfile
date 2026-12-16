# Dùng ảnh Airflow đi kèm Python làm môi trường nền cho bộ lập lịch.
FROM apache/airflow:2.10.4-python3.12

# Chuyển sang tài khoản quản trị trong ảnh để cài công cụ Docker từ kho gói hệ điều hành.
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends docker.io \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Quay về tài khoản chạy Airflow để cài gói cho phép DAG gọi DockerOperator.
USER airflow
RUN pip install --no-cache-dir "apache-airflow-providers-docker==3.14.1"
