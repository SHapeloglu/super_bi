# SuperBI (FastAPI) arka uç imajı. Arayüz (frontend) bu imaja girmez; host nginx diskten sunar.
# Adımlar: Python imajı, bağımlılıklar, app klasörü, uvicorn ile başlatma (port 8000).
# DİKKAT: USER tanımlı değil; konteyner root olarak çalışır (düzeltilmedi, bilgi amaçlı).
FROM python:3.12-slim
# MSSQL: pyodbc (sürücü paketi, lazy install ile kurulur) unixODBC kütüphanesini (libodbc.so.2) ve
# "ODBC Driver 18 for SQL Server" sürücüsünü sistemden bekler. Bunlar pip ile kurulamaz; imajda hazır olmalı.
# ACCEPT_EULA=Y Microsoft ODBC sürücü lisansını kabul eder.
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl gnupg ca-certificates \
 && curl -sSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
 && curl -sSL https://packages.microsoft.com/config/debian/12/prod.list -o /etc/apt/sources.list.d/mssql-release.list \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
 && apt-get purge -y --auto-remove curl gnupg \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/superbi
# Önce bağımlılık dosyası kopyalanır: kod değişse bile pip katmanı önbellekten gelir.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Yalnız app klasörü kopyalanır. Veriler (data) imaja girmez; compose ile dışarıdan bağlanır.
COPY app ./app
EXPOSE 8000
# uvicorn tek işçi ile 0.0.0.0:8000 üzerinde çalışır (konteyner içinde). Dışa açılış docker-compose'ta yapılır.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
