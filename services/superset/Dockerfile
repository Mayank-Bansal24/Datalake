FROM apache/superset:4.0.1

USER root

# Install MySQL driver (pymysql) so Superset can connect to StarRocks
# Also install cryptography for secure connections
RUN pip install --no-cache-dir \
    pymysql==1.1.1 \
    cryptography==42.0.8

USER superset
